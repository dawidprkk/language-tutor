from tutor_agent.latency import ReplyDelays


def test_summary_gives_median_and_slowest():
    delays = ReplyDelays()
    for seconds in (0.9, 1.1, 2.0):
        delays.add(seconds)
    assert delays.summary() == "reply delay: 3 replies, median 1100 ms, slowest 2000 ms"


def test_replies_without_a_delay_are_skipped():
    delays = ReplyDelays()
    delays.add(None)
    assert delays.summary() == "reply delay: no replies measured"
