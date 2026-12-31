#![warn(rust_2018_idioms)]
#![cfg(all(feature = "full", tokio_unstable, target_os = "linux"))]

//! Stress probes for the wakeup protocol at PR #8479 head 250002e8: a host
//! that blocks on `event_fd` with `next_sleep` as the timeout must never
//! sleep with work queued and no notification coming. A watchdog pipe in the
//! same poll set turns a stuck host into a failure instead of a hang.

use std::os::fd::{AsRawFd, FromRawFd, OwnedFd};
use std::sync::atomic::{AtomicUsize, Ordering::SeqCst};
use std::sync::Arc;
use std::time::{Duration, Instant};

use tokio::runtime::{Builder, EventLoop, LocalEventLoop, LocalOptions};

const ZERO: Option<Duration> = Some(Duration::ZERO);

fn event_loop() -> EventLoop {
    Builder::new_current_thread()
        .enable_all()
        .build_event_loop()
        .unwrap()
}

fn local_event_loop() -> LocalEventLoop {
    Builder::new_current_thread()
        .enable_all()
        .build_local_event_loop(LocalOptions::default())
        .unwrap()
}

/// A pipe whose read end the host polls next to the loop's descriptor, and
/// whose write end a watchdog thread fires if the host is idle for too long.
struct Watchdog {
    reader: OwnedFd,
    write_fd: i32,
}

impl Watchdog {
    fn new() -> Watchdog {
        let mut fds = [0i32; 2];
        let ret = unsafe { libc::pipe2(fds.as_mut_ptr(), libc::O_CLOEXEC) };
        assert_eq!(ret, 0, "{}", std::io::Error::last_os_error());
        Watchdog {
            // SAFETY: a fresh descriptor, owned from here.
            reader: unsafe { OwnedFd::from_raw_fd(fds[0]) },
            write_fd: fds[1],
        }
    }

    fn arm(&self, after: Duration) {
        let fd = self.write_fd;
        std::thread::spawn(move || {
            std::thread::sleep(after);
            let byte = [1u8];
            // SAFETY: the descriptor outlives the test, and a failed write
            // (the test is over) is ignored.
            unsafe { libc::write(fd, byte.as_ptr().cast(), 1) };
        });
    }

    fn pollfds(&self, el_fd: Option<i32>) -> Vec<libc::pollfd> {
        let mut fds = Vec::new();
        if let Some(fd) = el_fd {
            fds.push(libc::pollfd {
                fd,
                events: libc::POLLIN,
                revents: 0,
            });
        }
        fds.push(libc::pollfd {
            fd: self.reader.as_raw_fd(),
            events: libc::POLLIN,
            revents: 0,
        });
        fds
    }
}

/// Whether the watchdog fired in `fds`.
fn fired(fds: &[libc::pollfd]) -> bool {
    fds.last().unwrap().revents != 0
}

/// Spawns from other threads, with the host blocked on the descriptor.
#[test]
fn probe_g_remote_spawn_storm() {
    const THREADS: usize = 8;
    const PER_THREAD: usize = 4_000;

    let mut el = event_loop();
    let done = Arc::new(AtomicUsize::new(0));
    let total = THREADS * PER_THREAD;

    let watchdog = Watchdog::new();
    watchdog.arm(Duration::from_secs(10));

    let mut spawners = Vec::new();
    for _ in 0..THREADS {
        let handle = el.handle().clone();
        let done = done.clone();
        spawners.push(std::thread::spawn(move || {
            for i in 0..PER_THREAD {
                let done = done.clone();
                handle.spawn(async move {
                    done.fetch_add(1, SeqCst);
                });
                if i % 64 == 0 {
                    std::thread::yield_now();
                }
            }
        }));
    }

    let start = Instant::now();
    let fd = el.event_fd().map(|f| f.as_raw_fd());
    let mut ticks = 0u64;
    loop {
        assert!(
            start.elapsed() < Duration::from_secs(30),
            "stalled at {} of {total}",
            done.load(SeqCst)
        );
        loop {
            el.tick(256);
            ticks += 1;
            if el.next_sleep() != ZERO {
                break;
            }
        }
        if done.load(SeqCst) >= total {
            break;
        }
        // Only block when the loop says it has nothing.
        let timeout = match el.next_sleep() {
            Some(d) => d.as_millis().try_into().unwrap_or(i32::MAX),
            None => -1,
        };
        let mut fds = watchdog.pollfds(fd);
        let n = unsafe { libc::poll(fds.as_mut_ptr(), fds.len() as _, timeout) };
        assert!(n >= 0, "{}", std::io::Error::last_os_error());
        assert!(
            !fired(&fds),
            "the host slept 10s with {} of {total} done",
            done.load(SeqCst)
        );
    }
    for s in spawners {
        s.join().unwrap();
    }
    eprintln!(
        "G: {total} spawns, {ticks} ticks, {:?}",
        start.elapsed()
    );
}

/// The host thread wakes tasks itself between a turn and its `next_sleep`,
/// which a `LocalEventLoop` reports without notifying.
#[test]
fn probe_h_own_thread_spawn_between_turn_and_sleep() {
    const ROUNDS: usize = 200_000;

    let mut el = local_event_loop();
    let done = Arc::new(AtomicUsize::new(0));

    let watchdog = Watchdog::new();
    watchdog.arm(Duration::from_secs(10));

    let fd = el.event_fd().map(|f| f.as_raw_fd());
    let start = Instant::now();
    for _ in 0..ROUNDS {
        let task_done = done.clone();
        el.handle().spawn(async move {
            task_done.fetch_add(1, SeqCst);
        });
        // The spawn's wakeup arrives on the host's own thread here.
        assert_eq!(el.next_sleep(), ZERO, "the spawn was not reported");

        loop {
            el.tick(64);
            if el.next_sleep() != ZERO {
                break;
            }
        }
        // Nothing left: the host sleeps until the next spawn above.
        let timeout = match el.next_sleep() {
            Some(d) => d.as_millis().try_into().unwrap_or(i32::MAX),
            None => 0,
        };
        let mut fds = watchdog.pollfds(fd);
        let n = unsafe { libc::poll(fds.as_mut_ptr(), fds.len() as _, timeout) };
        assert!(n >= 0, "{}", std::io::Error::last_os_error());
        assert!(!fired(&fds), "the host slept 10s at round {}", done.load(SeqCst));
    }
    eprintln!("H: {} done in {:?}", done.load(SeqCst), start.elapsed());
}
