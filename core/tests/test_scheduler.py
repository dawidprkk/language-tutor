from tutor_core.exposures import LEARNED_THRESHOLD
from tutor_core.scheduler import Outcome, WordState, WordStatus, gap, review


def test_new_state():
    s = WordState.new()
    assert s.status == WordStatus.NEW
    assert s.due_session is None
    assert s.weighted_exposures == 0


def test_gap_after_list_grows_by_one():
    assert [gap(i) for i in range(10)] == [1, 1, 1, 2, 3, 4, 4, 5, 6, 7]


def test_on_time_sequence():
    s, session, dues = WordState.new(), 1, []
    for _ in range(8):
        s = review(s, session, Outcome.NORMAL, 1.0)
        assert s.due_session is not None
        dues.append(s.due_session)
        session = s.due_session
    assert dues == [2, 3, 4, 6, 9, 13, 17, 22]


def test_struggled_resets():
    s = WordState.new()
    for n in range(1, 5):
        s = review(s, n, Outcome.NORMAL, 1.0)
    s = review(s, 10, Outcome.STRUGGLED, 1.0)
    assert s.stability == 0
    assert s.due_session == 11


def test_strong_skips_ahead():
    s = WordState.new()
    for n in range(1, 3):
        s = review(s, n, Outcome.NORMAL, 1.0)
    normal = review(s, 3, Outcome.NORMAL, 1.0)
    strong = review(s, 3, Outcome.STRONG, 1.0)
    assert strong.stability == normal.stability + 1
    assert strong.due_session > normal.due_session


def test_status_transitions():
    s = WordState.new()
    s = review(s, 1, Outcome.NORMAL, 1.0)
    assert s.status == WordStatus.LEARNING
    s = review(s, 2, Outcome.NORMAL, LEARNED_THRESHOLD - 1.0)
    assert s.status == WordStatus.KNOWN
    assert s.weighted_exposures == LEARNED_THRESHOLD


def test_review_does_not_mutate():
    s = WordState.new()
    review(s, 1, Outcome.NORMAL, 1.0)
    assert s == WordState.new()
