import pytest
from studio.character_review import review_candidate, validate_review, MODEL_ID
from studio.util import StudioError


class Reviewer:
    def __init__(self, logits, index):
        self.logits, self.index = logits,index

    def choose(self, paths, prompt, options):
        assert len(paths)==1 and len(options)==3
        return {"logits":self.logits,"index":self.index,"seconds":0.1}


def test_advisory_results_and_abstention():
    spec = {"model":MODEL_ID,"checks":["anatomy","pose"],"min_logit_margin":1}
    v = review_candidate(Reviewer({"A":0,"B":4,"C":1},1),"test.png","character",spec)
    assert v["advisory_only"] and v["checks"]["pose"]["status"]=="suspected_issue"
    v = review_candidate(Reviewer({"A":1,"B":0.9,"C":0},0),"test.png","character",spec)
    assert v["checks"]["anatomy"]["status"]=="uncertain"


def test_reject_unknown_models_and_checks():
    for spec in [{"model":"unknown","checks":["pose"]},{"model":MODEL_ID,"checks":["other"]}]:
        with pytest.raises(StudioError):
            validate_review(spec)
