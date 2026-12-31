#![warn(rust_2018_idioms)]
#![cfg(all(feature = "full", tokio_unstable, target_os = "linux"))]

//! Scratch probes for PR #8479 at 250002e8: reproduce the two reports on the
//! head, and try a contract-respecting variant of the first.

use std::io::Write;
use std::os::fd::{AsRawFd, FromRawFd, OwnedFd};
use std::time::{Duration, Instant};

use tokio::runtime::{Builder, EventLoop};

const ZERO: Option<Duration> = Some(Duration::ZERO);

fn event_loop() -> EventLoop {
    Builder::new_current_thread()
        .enable_all()
        .build_event_loop()
        .unwrap()
}

fn reader(el: &EventLoop) -> (tokio::task::JoinHandle<()>, std::os::unix::net::UnixStream) {
    let (a, b) = std::os::unix::net::UnixStream::pair().unwrap();
    a.set_nonblocking(true).unwrap();
    let _enter = el.enter();
    let a = tokio::net::UnixStream::from_std(a).unwrap();
    let jh = el.handle().spawn(async move { a.readable().await.unwrap() });
    (jh, b)
}

fn drain(el: &mut EventLoop) {
    loop {
        el.tick(4);
        if el.next_sleep() != ZERO {
            return;
        }
    }
}

struct EdgeHost {
    epoll: OwnedFd,
}

impl EdgeHost {
    fn new(el: &EventLoop) -> EdgeHost {
        let epoll = unsafe {
            let fd = libc::epoll_create1(libc::EPOLL_CLOEXEC);
            assert!(fd >= 0, "{}", std::io::Error::last_os_error());
            OwnedFd::from_raw_fd(fd)
        };
        let mut event = libc::epoll_event {
            events: (libc::EPOLLIN | libc::EPOLLET) as u32,
            u64: 0,
        };
        let fd = el.event_fd().expect("event_fd");
        let ret = unsafe {
            libc::epoll_ctl(
                epoll.as_raw_fd(),
                libc::EPOLL_CTL_ADD,
                fd.as_raw_fd(),
                &mut event,
            )
        };
        assert_eq!(ret, 0, "{}", std::io::Error::last_os_error());
        EdgeHost { epoll }
    }

    fn wait(&self, timeout: Duration) -> bool {
        let mut event = libc::epoll_event { events: 0, u64: 0 };
        let timeout = timeout.as_millis().try_into().unwrap_or(i32::MAX);
        let n = unsafe { libc::epoll_wait(self.epoll.as_raw_fd(), &mut event, 1, timeout) };
        assert!(n >= 0, "{}", std::io::Error::last_os_error());
        n > 0
    }
}

/// membphis's report, verbatim in effect: tick(0) leaves `driver_fresh`, the
/// host waits although `next_sleep` is ZERO, and the tick after the edge
/// skips the driver.
#[test]
fn probe_a_tick_zero_then_wait_while_zero() {
    let mut el = event_loop();
    let (read, mut peer) = reader(&el);
    drain(&mut el);

    let queued = el.handle().spawn(async {});
    assert_eq!(el.tick(0), 0);
    assert_eq!(el.next_sleep(), ZERO);

    let host = EdgeHost::new(&el);
    assert!(!host.wait(Duration::ZERO));

    peer.write_all(b"x").unwrap();
    assert!(host.wait(Duration::from_secs(1)));

    let ran = el.tick(64);
    let next = el.next_sleep();
    let another_edge = host.wait(Duration::from_millis(20));
    eprintln!(
        "A: ran={ran} queued={} read={} next={next:?} another_edge={another_edge}",
        queued.is_finished(),
        read.is_finished()
    );
    assert!(
        read.is_finished() || next == ZERO || another_edge,
        "A: the host has no reason to tick again"
    );
}

/// The same start, but the host follows the documented loop: tick until
/// `next_sleep` is not ZERO, and only then wait.
#[test]
fn probe_b_tick_zero_then_contract_loop() {
    let mut el = event_loop();
    let (read, mut peer) = reader(&el);
    drain(&mut el);

    let queued = el.handle().spawn(async {});
    assert_eq!(el.tick(0), 0);
    assert_eq!(el.next_sleep(), ZERO);

    while el.next_sleep() == ZERO {
        el.tick(64);
    }

    let host = EdgeHost::new(&el);
    peer.write_all(b"x").unwrap();
    assert!(host.wait(Duration::from_secs(1)), "B: no edge for the host");
    let ran = el.tick(64);
    let next = el.next_sleep();
    eprintln!(
        "B: ran={ran} queued={} read={} next={next:?}",
        queued.is_finished(),
        read.is_finished()
    );
    assert!(
        read.is_finished() || next == ZERO,
        "B: the host has no reason to tick again"
    );
}

/// The write lands between tick(0) and the tick the contract prescribes.
#[test]
fn probe_c_write_between_tick_zero_and_tick() {
    let mut el = event_loop();
    let (read, mut peer) = reader(&el);
    drain(&mut el);

    let _queued = el.handle().spawn(async {});
    assert_eq!(el.tick(0), 0);
    let host = EdgeHost::new(&el);
    peer.write_all(b"x").unwrap();
    while el.next_sleep() == ZERO {
        el.tick(64);
    }
    let next = el.next_sleep();
    let edge = host.wait(Duration::ZERO);
    eprintln!(
        "C: read={} next={next:?} edge_pending={edge}",
        read.is_finished()
    );
    assert!(
        read.is_finished() || next == ZERO || edge,
        "C: the host has no reason to tick again"
    );
}

/// The driver scene the edge support was added for: one turn takes
/// `max_io_events_per_tick`, and the rest must keep the host ticking.
#[test]
fn probe_d_backlog_is_reported() {
    let mut el = Builder::new_current_thread()
        .enable_all()
        .max_io_events_per_tick(4)
        .build_event_loop()
        .unwrap();
    let (tasks, peers): (Vec<_>, Vec<_>) = (0..16).map(|_| reader(&el)).unzip();
    let host = EdgeHost::new(&el);
    drain(&mut el);
    while host.wait(Duration::ZERO) {
        drain(&mut el);
    }

    for mut peer in &peers {
        peer.write_all(b"x").unwrap();
    }
    assert!(host.wait(Duration::from_secs(1)));
    drain(&mut el);
    eprintln!(
        "D: done={} next={:?}",
        tasks.iter().all(|t| t.is_finished()),
        el.next_sleep()
    );
    assert!(tasks.iter().all(|task| task.is_finished()));
    assert_eq!(el.next_sleep(), None);
}

fn paused_loop() -> EventLoop {
    Builder::new_current_thread()
        .enable_time()
        .start_paused(true)
        .build_event_loop()
        .unwrap()
}

/// A host that drives the loop the way the rustdoc says, with a paused clock.
#[test]
fn probe_e_paused_clock_tick_host() {
    let mut el = paused_loop();
    let jh = el
        .handle()
        .spawn(async { tokio::time::sleep(Duration::from_millis(2)).await });
    let start = Instant::now();
    let mut ticks = 0;
    while !jh.is_finished() && start.elapsed() < Duration::from_secs(2) {
        el.tick(64);
        ticks += 1;
        if let Some(d) = el.next_sleep() {
            std::thread::sleep(d.min(Duration::from_millis(20)));
        }
    }
    eprintln!(
        "E: finished={} ticks={ticks} next={:?} elapsed={:?}",
        jh.is_finished(),
        el.next_sleep(),
        start.elapsed()
    );
    assert!(jh.is_finished(), "E: a paused timer never fired");
}

/// The same clock, driven with `park`, which is what works today.
#[test]
fn probe_f_paused_clock_park_host() {
    let mut el = paused_loop();
    let jh = el
        .handle()
        .spawn(async { tokio::time::sleep(Duration::from_millis(2)).await });
    let start = Instant::now();
    while !jh.is_finished() && start.elapsed() < Duration::from_secs(2) {
        el.park(None);
        el.tick(64);
    }
    eprintln!(
        "F: finished={} elapsed={:?}",
        jh.is_finished(),
        start.elapsed()
    );
    assert!(jh.is_finished(), "F: a paused timer never fired under park");
}
