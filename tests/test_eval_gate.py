import math

from eval.gate import find_problems

OK = {"faithfulness": 0.9, "answer_relevancy": 0.8}


def test_complete_run_above_thresholds_has_no_problems():
    assert find_problems(OK, {"faithfulness": 0.7}, expected=3, received=3) == []


def test_metric_not_computed_is_a_problem_even_with_zero_threshold():
    problems = find_problems({"faithfulness": math.nan}, {"faithfulness": 0.0}, expected=3, received=3)
    assert len(problems) == 1 and "faithfulness" in problems[0]


def test_unanswered_questions_are_a_problem():
    problems = find_problems(OK, {}, expected=5, received=3)
    assert len(problems) == 1 and "2" in problems[0]


def test_score_below_threshold_beyond_tolerance_is_a_problem():
    assert find_problems(OK, {"answer_relevancy": 0.9}, expected=1, received=1)
    assert find_problems(OK, {"answer_relevancy": 0.81}, expected=1, received=1) == []
