"""The motivational sentence of the day (D2-132): a fixed list, chosen by the date."""

from datetime import date, timedelta

import pytest

from motivation import MAX_CHARS, SENTENCES, check, sentence_for


def test_the_list_has_100_different_sentences_one_line_each():
    assert len(SENTENCES) == 100
    check(SENTENCES)  # the accepted case: the real list passes its own check


def test_the_same_day_gives_the_same_sentence():
    assert sentence_for(date(2026, 12, 16)) == sentence_for(date(2026, 12, 16))


def test_two_consecutive_days_never_give_the_same_sentence():
    day = date(2026, 12, 1)
    for offset in range(400):  # more than a year, across the end of the list
        today = day + timedelta(days=offset)
        assert sentence_for(today) != sentence_for(today + timedelta(days=1))


def test_100_days_in_a_row_use_every_sentence_once_then_the_list_starts_again():
    start = date(2026, 12, 16)
    used = [sentence_for(start + timedelta(days=offset)) for offset in range(100)]
    assert sorted(used) == sorted(SENTENCES)
    assert sentence_for(start + timedelta(days=100)) == used[0]


def test_an_empty_list_is_refused():
    with pytest.raises(ValueError, match="empty"):
        check([])


def test_an_empty_sentence_is_refused():
    with pytest.raises(ValueError, match="a sentence is empty"):
        check(["Chief, vai.", "   "])


def test_a_sentence_on_two_lines_is_refused():
    with pytest.raises(ValueError, match="more than one line"):
        check(["Chief, vai.\nAdesso."])


def test_a_sentence_too_long_for_the_phone_is_refused():
    with pytest.raises(ValueError, match="longer than"):
        check(["x" * (MAX_CHARS + 1)])
    check(["x" * MAX_CHARS])  # exactly the limit is accepted


def test_two_equal_sentences_are_refused():
    with pytest.raises(ValueError, match="the same"):
        check(["Chief, vai.", "July, respira.", "Chief, vai."])
