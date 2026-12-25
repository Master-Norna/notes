// Reproducer / probe for tokio issue #8923 (MAX_RW_COUNT short-write stall)
// and the read-side sibling question. Modes:
//   write       — the issue's reproducer: 2 GiB write_all over loopback TCP
//   read_tcp    — TCP read side with >2 GiB read buffer (window-scaling capped queue)
//   write_uds   — UDS write side, 2 GiB write_all (no window: MAX_RW_COUNT reachable)
//   read_uds    — UDS read side: writer queues > MAX_RW_COUNT then goes silent
//   backpressure— 256 MiB of 64 KiB writes against a reading peer (syscall-count benchmark)
use std::sync::atomic::{AtomicU64, Ordering};
use std::time::{Duration, Instant};
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};
use tokio::time::timeout;

const TWO_GIB: usize = 1usize << 31;
/// MAX_RW_COUNT on x86_64 with 4 KiB pages: INT_MAX & PAGE_MASK
const MAX_RW_COUNT: usize = 2_147_479_552;

static RECV: AtomicU64 = AtomicU64::new(0);

#[tokio::main(flavor = "multi_thread", worker_threads = 4)]
async fn main() {
    let args: Vec<String> = std::env::args().collect();
    let mode = args.get(1).map(|s| s.as_str()).unwrap_or("");
    let t0 = Instant::now();
    match mode {
        "write" => write_stall().await,
        "read_tcp" => read_tcp_stall().await,
        "write_uds" => write_uds_stall().await,
        "read_uds" => read_uds_stall().await,
        "backpressure" => backpressure().await,
        "backpressure_slow" => backpressure_slow().await,
        _ => {
            println!("usage: r8923 <write|read_tcp|write_uds|read_uds|backpressure>");
            std::process::exit(2);
        }
    }
    println!("MODE={mode} elapsed={:.2}s", t0.elapsed().as_secs_f64());
}

/// The issue's reproducer, verbatim, plus a received-bytes counter.
async fn write_stall() {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let addr = listener.local_addr().unwrap();

    tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let mut buf = vec![0u8; 1024 * 1024];
        loop {
            match stream.read(&mut buf).await {
                Ok(0) | Err(_) => break,
                Ok(n) => {
                    RECV.fetch_add(n as u64, Ordering::Relaxed);
                }
            }
        }
    });

    let mut stream = TcpStream::connect(addr).await.unwrap();
    let data = vec![0xABu8; TWO_GIB];

    let result = timeout(Duration::from_secs(8), stream.write_all(&data)).await;
    match &result {
        Ok(Ok(())) => println!("WRITE_RESULT=OK no stall"),
        Ok(Err(e)) => println!("WRITE_RESULT=ERR {e}"),
        Err(_) => println!("WRITE_RESULT=ELAPSED stalled"),
    }
    tokio::time::sleep(Duration::from_millis(300)).await;
    println!("RECV={} (want {})", RECV.load(Ordering::Relaxed), TWO_GIB);
}

/// TCP read side: writer pushes 1 GiB chunks (below MAX_RW_COUNT, so the
/// write-side bug cannot interfere); reader uses a >2 GiB buffer.
/// Prediction: the receive queue can never exceed the window-scaling cap
/// (wscale <= 14 => ~1.07 GiB), so no read is ever truncated by MAX_RW_COUNT
/// with data left behind => no stall.
async fn read_tcp_stall() {
    use std::os::unix::io::AsRawFd;
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let addr = listener.local_addr().unwrap();

    let writer = tokio::spawn(async move {
        let mut w = TcpStream::connect(addr).await.unwrap();
        let chunk = vec![0xCDu8; 1 << 30]; // 1 GiB < MAX_RW_COUNT
        let mut total = 0u64;
        for i in 0..4u32 {
            match timeout(Duration::from_secs(10), w.write_all(&chunk)).await {
                Ok(Ok(())) => {
                    total += chunk.len() as u64;
                    println!("writer: chunk {i} ok, total {total}");
                }
                other => {
                    println!("writer: chunk {i} ended {other:?} (peer buffer full at {total})");
                    break;
                }
            }
        }
        println!("writer: done, total={total}");
    });

    let (tokio_stream, _) = listener.accept().await.unwrap();
    let mut std_s = tokio_stream.into_std().unwrap();
    let want: libc::c_int = 1_073_741_820; // kernel doubles => ~2 GiB
    setsockopt_buf(std_s.as_raw_fd(), libc::SO_RCVBUF, want);
    println!(
        "SO_RCVBUF effective={}",
        getsockopt_buf(std_s.as_raw_fd(), libc::SO_RCVBUF)
    );
    std_s.set_nonblocking(true).unwrap();
    let mut reader = TcpStream::from_std(std_s).unwrap();

    tokio::time::sleep(Duration::from_secs(2)).await;
    let mut buf = vec![0u8; TWO_GIB]; // > MAX_RW_COUNT
    let r1 = timeout(Duration::from_secs(5), reader.read(&mut buf)).await;
    match &r1 {
        Ok(Ok(n)) => println!(
            "read1={n} short_vs_request={} is_MAX_RW_COUNT={}",
            *n < TWO_GIB,
            *n == MAX_RW_COUNT
        ),
        Ok(Err(e)) => println!("read1=ERR {e}"),
        Err(_) => println!("read1=ELAPSED stalled"),
    }
    let r2 = timeout(Duration::from_secs(8), reader.read(&mut buf)).await;
    match &r2 {
        Ok(Ok(n)) => println!("read2={n} RECOVERED (no permanent stall on TCP read side)"),
        Ok(Err(e)) => println!("read2=ERR {e}"),
        Err(_) => println!("read2=ELAPSED STALLED read-side bug reproduced"),
    }
    writer.abort();
}

fn setsockopt_buf(fd: std::os::unix::io::RawFd, opt: libc::c_int, val: libc::c_int) -> libc::c_int {
    unsafe {
        libc::setsockopt(
            fd,
            libc::SOL_SOCKET,
            opt,
            &val as *const _ as *const libc::c_void,
            std::mem::size_of::<libc::c_int>() as libc::socklen_t,
        )
    }
}

fn getsockopt_buf(fd: std::os::unix::io::RawFd, opt: libc::c_int) -> libc::c_int {
    let mut val: libc::c_int = 0;
    let mut len: libc::socklen_t = std::mem::size_of::<libc::c_int>() as libc::socklen_t;
    unsafe {
        libc::getsockopt(
            fd,
            libc::SOL_SOCKET,
            opt,
            &mut val as *mut _ as *mut libc::c_void,
            &mut len,
        );
    }
    val
}

/// UDS write side: 2 GiB write_all over a UnixStream pair with enlarged
/// buffers. The receiver reads continuously. UDS has no TCP window, so a
/// single write can carry MAX_RW_COUNT bytes while the sender is still
/// writable.
async fn write_uds_stall() {
    use std::os::unix::io::AsRawFd;
    let (a, b) = std::os::unix::net::UnixStream::pair().unwrap();
    // 1073741820 * 2 = 2147483640 < INT_MAX (avoid int overflow in the kernel)
    let want: libc::c_int = 1_073_741_820;
    setsockopt_buf(a.as_raw_fd(), libc::SO_SNDBUF, want);
    setsockopt_buf(a.as_raw_fd(), libc::SO_RCVBUF, want);
    setsockopt_buf(b.as_raw_fd(), libc::SO_SNDBUF, want);
    setsockopt_buf(b.as_raw_fd(), libc::SO_RCVBUF, want);
    println!(
        "a: SNDBUF={} RCVBUF={} | b: SNDBUF={} RCVBUF={}",
        getsockopt_buf(a.as_raw_fd(), libc::SO_SNDBUF),
        getsockopt_buf(a.as_raw_fd(), libc::SO_RCVBUF),
        getsockopt_buf(b.as_raw_fd(), libc::SO_SNDBUF),
        getsockopt_buf(b.as_raw_fd(), libc::SO_RCVBUF),
    );
    a.set_nonblocking(true).unwrap();
    b.set_nonblocking(true).unwrap();

    let mut w = tokio::net::UnixStream::from_std(a).unwrap();
    tokio::spawn(async move {
        let mut r = tokio::net::UnixStream::from_std(b).unwrap();
        let mut buf = vec![0u8; 1 << 20];
        loop {
            match r.read(&mut buf).await {
                Ok(0) | Err(_) => break,
                Ok(n) => {
                    RECV.fetch_add(n as u64, Ordering::Relaxed);
                }
            }
        }
    });

    let data = vec![0xEFu8; TWO_GIB];
    let result = timeout(Duration::from_secs(8), w.write_all(&data)).await;
    match &result {
        Ok(Ok(())) => println!("WRITE_RESULT=OK no stall"),
        Ok(Err(e)) => println!("WRITE_RESULT=ERR {e}"),
        Err(_) => println!("WRITE_RESULT=ELAPSED stalled"),
    }
    tokio::time::sleep(Duration::from_millis(300)).await;
    println!("RECV={} (want {})", RECV.load(Ordering::Relaxed), TWO_GIB);
}

/// UDS read side: the writer fills the receiver's buffer with 64 MiB chunks
/// until one would block, then goes completely silent (no more data, no
/// shutdown). 32*64MiB = 2GiB = 2147483648 > MAX_RW_COUNT (2147479552) by
/// 4096; whether the queue actually exceeds MAX_RW_COUNT depends on the
/// effective SO_RCVBUF and the kernel's memory accounting — the program
/// prints read1's exact size, which settles it:
///   read1 == MAX_RW_COUNT  => kernel clamped, bytes stranded => bug live
///   read1 == queued total  => capacity below the clamp => bug unreachable
///
/// Pass `shutdown` as second arg for the control run: the writer shuts down
/// its write side only after the reader's first read, so a hangup edge
/// (EPOLLRDHUP / EPOLLHUP — UDS has no FIN) wakes the reader and the stranded
/// bytes come back — proving they were really in the queue. Writer and reader
/// are ordered with oneshot barriers (queued / read1_done / shutdown_done) so
/// the shutdown is guaranteed to be a NEW event after read1 cleared readiness.
async fn read_uds_stall() {
    use std::os::unix::io::AsRawFd;
    let do_shutdown = std::env::args().nth(2).as_deref() == Some("shutdown");
    let (a, b) = std::os::unix::net::UnixStream::pair().unwrap();
    let want: libc::c_int = 1_073_741_820;
    setsockopt_buf(a.as_raw_fd(), libc::SO_SNDBUF, want);
    setsockopt_buf(a.as_raw_fd(), libc::SO_RCVBUF, want);
    setsockopt_buf(b.as_raw_fd(), libc::SO_SNDBUF, want);
    setsockopt_buf(b.as_raw_fd(), libc::SO_RCVBUF, want);
    println!(
        "a: SNDBUF={} RCVBUF={} | b: SNDBUF={} RCVBUF={} (do_shutdown={do_shutdown})",
        getsockopt_buf(a.as_raw_fd(), libc::SO_SNDBUF),
        getsockopt_buf(a.as_raw_fd(), libc::SO_RCVBUF),
        getsockopt_buf(b.as_raw_fd(), libc::SO_SNDBUF),
        getsockopt_buf(b.as_raw_fd(), libc::SO_RCVBUF),
    );
    a.set_nonblocking(true).unwrap();
    b.set_nonblocking(true).unwrap();

    let mut w = tokio::net::UnixStream::from_std(a).unwrap();
    let mut r = tokio::net::UnixStream::from_std(b).unwrap();

    // Ordering barriers (fix for the control-run race): the original version
    // had the reader sleep a fixed 2s while the writer queued 2.5 GiB and then
    // shut down, so the shutdown could land *before* read1 — the recovery then
    // proved nothing about a post-read1 edge. Now:
    //   queued       : writer has finished queueing all data
    //   read1_done   : reader has performed its first (short) read
    //   shutdown_done: writer has shut down (control only)
    let (queued_tx, queued_rx) = tokio::sync::oneshot::channel::<()>();
    let (read1_tx, read1_rx) = tokio::sync::oneshot::channel::<()>();
    let (shutdown_tx, shutdown_rx) = tokio::sync::oneshot::channel::<()>();

    let writer = tokio::spawn(async move {
        let chunk = vec![0x42u8; 1 << 26]; // 64 MiB
        let mut total = 0u64;
        for i in 0..40u32 {
            match timeout(Duration::from_secs(2), w.write_all(&chunk)).await {
                Ok(Ok(())) => {
                    total += chunk.len() as u64;
                }
                _ => {
                    println!("writer: chunk {i} would block; total queued >= {total}, going silent");
                    break;
                }
            }
        }
        println!("writer: queued {total} bytes; signalling reader");
        let _ = queued_tx.send(());
        if do_shutdown {
            // Wait until the reader has done its first read, so the hangup edge
            // is a NEW event after that read cleared EPOLLIN readiness.
            let _ = read1_rx.await;
            println!("writer: shutting down write side (control)");
            let _ = w.shutdown().await;
            let _ = shutdown_tx.send(());
            std::future::pending::<()>().await;
        } else {
            // hold the socket open, send nothing more, ever
            std::future::pending::<()>().await;
        }
    });

    // Wait for the writer to finish queueing (replaces the old fixed 2s sleep).
    let _ = queued_rx.await;
    let mut buf = vec![0u8; TWO_GIB]; // > MAX_RW_COUNT
    let r1 = timeout(Duration::from_secs(5), r.read(&mut buf)).await;
    match &r1 {
        Ok(Ok(n)) => println!(
            "read1={n} is_MAX_RW_COUNT={} stranding_possible={}",
            *n == MAX_RW_COUNT,
            *n >= MAX_RW_COUNT
        ),
        Ok(Err(e)) => println!("read1=ERR {e}"),
        Err(_) => println!("read1=ELAPSED stalled"),
    }
    let _ = read1_tx.send(());
    if do_shutdown {
        // read2 must only run after the writer's shutdown completes, so the
        // hangup edge is genuinely delivered after read1's readiness clear.
        let _ = shutdown_rx.await;
    }
    let r2 = timeout(Duration::from_secs(8), r.read(&mut buf)).await;
    match &r2 {
        Ok(Ok(n)) => println!("read2={n} RECOVERED"),
        Ok(Err(e)) => println!("read2=ERR {e}"),
        Err(_) => println!("read2=ELAPSED STALLED read-side bug reproduced"),
    }
    writer.abort();
}

/// Backpressure benchmark: 256 MiB in 64 KiB writes against a peer that reads
/// 1 MiB at a time. Run under `strace -c -e trace=sendto,sendmsg,write,writev`
/// to compare syscall counts between variants.
async fn backpressure() {
    const TOTAL: u64 = 256 << 20;
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let addr = listener.local_addr().unwrap();
    let reader = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let mut buf = vec![0u8; 1 << 20];
        let mut total = 0u64;
        while total < TOTAL {
            match stream.read(&mut buf).await {
                Ok(0) | Err(_) => break,
                Ok(n) => total += n as u64,
            }
        }
        total
    });
    let mut w = TcpStream::connect(addr).await.unwrap();
    let chunk = vec![0x11u8; 1 << 16]; // 64 KiB
    let t0 = Instant::now();
    let mut written = 0u64;
    while written < TOTAL {
        w.write_all(&chunk).await.unwrap();
        written += chunk.len() as u64;
    }
    println!(
        "BACKPRESSURE wrote={written} in {:.2}s",
        t0.elapsed().as_secs_f64()
    );
    let _ = reader.await;
}

/// Same, but the reader paces itself (~200us per 64 KiB read) so the send
/// buffer stays near-full and genuine backpressure short writes are frequent.
/// This is the scenario where Option 2's "extra syscall per backpressure
/// episode" cost shows up.
async fn backpressure_slow() {
    const TOTAL: u64 = 256 << 20;
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let addr = listener.local_addr().unwrap();
    let reader = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let mut buf = vec![0u8; 1 << 16];
        let mut total = 0u64;
        while total < TOTAL {
            match stream.read(&mut buf).await {
                Ok(0) | Err(_) => break,
                Ok(n) => total += n as u64,
            }
            tokio::time::sleep(Duration::from_micros(200)).await;
        }
        total
    });
    let mut w = TcpStream::connect(addr).await.unwrap();
    let chunk = vec![0x11u8; 1 << 16]; // 64 KiB
    let t0 = Instant::now();
    let mut written = 0u64;
    while written < TOTAL {
        w.write_all(&chunk).await.unwrap();
        written += chunk.len() as u64;
    }
    println!(
        "BACKPRESSURE_SLOW wrote={written} in {:.2}s",
        t0.elapsed().as_secs_f64()
    );
    let _ = reader.await;
}