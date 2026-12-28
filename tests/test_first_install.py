"""No production credentials: synthetic comments, revisions and decisions only."""

from copy import deepcopy
import pytest
import json
import importlib.util
from pathlib import Path

adapter = Path(__file__).resolve().parents[1] / "enforcement/first_install.py"
spec = importlib.util.spec_from_file_location("first_install", adapter)
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)


def sample(rules, test_id, digest):
    review = {
        key: {
            "verdict": c.load_yaml(c.policy_root() / "evidence/predicate-types.yaml")[key]["passing_verdicts"][
                0
            ],
            "reason": "unit test only",
        }
        for key in rules["required_evidence"]
        if key not in ("human-approval/v1", "classification/v1", "test-result/v2")
    }
    review["independent-review/v2"].update(
        freshContext=True,
        findings=[],
        residualRisk=[],
        basis={
            "issue": {"reference": c.SITE + "#733", "acceptanceCriteriaReviewed": True},
            "fullDiff": {"inspected": True, "base": c.BASE, "head": c.HEAD},
            "validation": {"examined": True, "evidenceIds": [test_id]},
            "context": {"applicableContextReviewed": True, "paths": ["test"]},
            "counterexamples": {"searched": True, "scenarios": ["stale"]},
            "editedChange": False,
            "unverifiedAreas": [],
        },
    )

    def comment(actor, body):
        return dict(
            user=dict(id=actor, login=str(actor), type="User"),
            created_at="2",
            updated_at="2",
            body="/install " + digest + " " + body,
            id=actor,
            html_url="https://example.org/" + str(actor),
        )

    return [comment(721, json.dumps(review)), comment(c.OWNER, "approve dev " + c.HEAD + " 721")]


@pytest.fixture
def packet():
    keys = {"human-approval/v1", "independent-review/v2", "solution-sufficiency/v1"}
    return sample({"required_evidence": keys}, "test-id", "bundle"), keys


def decide(packet, actor=721):
    comments, keys = packet
    return c.decisions(comments, keys, "bundle", "test-id", actor, "1")


def test_bound_review_before_acceptance(packet):
    assert set(decide(packet)) == packet[1]


@pytest.mark.parametrize(
    "fault",
    [
        "owner",
        "edited",
        "stale",
        "missing",
        "duplicate",
        "early",
        "wrong-test",
        "edited-change",
        "stale-review",
        "untrusted-app",
        "different-actor",
    ],
)
def test_reject_unverified_decision(packet, fault):
    items, _ = packet
    if fault == "owner":
        with pytest.raises(ValueError):
            decide(packet, c.OWNER)
        return
    if fault == "edited":
        items[0]["updated_at"] = "3"
    elif fault == "stale":
        items[1]["body"] = items[1]["body"].replace(c.HEAD, c.BASE)
    elif fault == "missing":
        items.pop()
    elif fault == "duplicate":
        items.append(deepcopy(items[1]))
    elif fault == "early":
        items.reverse()
    elif fault == "wrong-test":
        items[0]["body"] = items[0]["body"].replace("test-id", "other")
    elif fault == "edited-change":
        items[0]["body"] = items[0]["body"].replace('"editedChange": false', '"editedChange": true')
    elif fault == "stale-review":
        items[0]["body"] = items[0]["body"].replace(c.BASE, c.HEAD)
    elif fault == "untrusted-app":
        items[0]["user"]["type"] = "Bot"
    elif fault == "different-actor":
        items[0]["user"]["id"] = 42
    with pytest.raises(ValueError):
        decide(packet)


@pytest.fixture
def grant(monkeypatch):
    monkeypatch.setattr(c, "ENV", dict(GITHUB_WORKFLOW_SHA="a" * 40, GITHUB_RUN_ID="1", GITHUB_RUN_ATTEMPT="2"))
    rules = dict(
        repository={"name": c.SITE},
        classification={"base_revision": c.BASE},
        process={"revision": c.PIN},
        adapter_mapping={"protected_branch": "dev"},
    )
    record = c.workflow("validation")
    record["workflow_repository"] = record.pop("repository")
    record.update(repository=c.SITE, producer_class="trusted-ci")
    return rules, record


def test_immutable_producer_only(grant):
    rules, record = grant
    c.check_installation(rules, c.SITE, record, c.HEAD)
    for key, value in dict(
        workflow_repository=c.SITE,
        workflow_ref=c.HEAD,
        run_id="42",
        workflow_path=".github/workflows/dev-evidence.yml",
        run_attempt="2",
        job="readiness",
        event="pull_request",
    ).items():
        with pytest.raises(ValueError):
            c.check_installation(rules, c.SITE, dict(record, **{key: value}), c.HEAD)
    with pytest.raises(ValueError):
        c.check_installation(rules, c.SITE, record, c.BASE)


@pytest.mark.parametrize("field", ["classification", "process", "repository", "adapter_mapping"])
def test_no_reuse(grant, field):
    rules, record = grant
    key = next(iter(rules[field]))
    rules[field][key] = "changed"
    with pytest.raises(ValueError):
        c.check_installation(rules, c.SITE, record, c.HEAD)


def test_artifact_tampering(tmp_path, monkeypatch):
    monkeypatch.setattr(c, "BUNDLE", tmp_path)
    log = tmp_path / "validation.log"
    log.write_bytes(b"original")
    before = c.fingerprint()
    log.write_bytes(b"changed")
    assert c.fingerprint() != before


@pytest.fixture
def grant_event(tmp_path, monkeypatch):
    path = tmp_path / "event.json"
    data = dict(
        sender=dict(id=c.OWNER),
        inputs=dict(authorize_installation="true", reviewer_id="721"),
        repository=dict(full_name=c.SOURCE),
    )
    path.write_text(json.dumps(data))
    sha = "a" * 40
    env = dict(
        GITHUB_EVENT_PATH=str(path),
        GITHUB_SHA=sha,
        GITHUB_ACTIONS="true",
        GITHUB_REPOSITORY=c.SOURCE,
        GITHUB_EVENT_NAME="workflow_dispatch",
        GITHUB_WORKFLOW_REF=c.SOURCE + "/" + c.PATH + "@refs/heads/main",
        GITHUB_REF="refs/heads/main",
        GITHUB_ACTOR_ID=str(c.OWNER),
        GITHUB_WORKFLOW_SHA=sha,
        GITHUB_JOB="validation",
        GITHUB_TRIGGERING_ACTOR="owner",
        GITHUB_ACTOR="owner",
    )
    monkeypatch.setattr(c, "ENV", env)

    def api(url):
        if url.endswith("/commits/main"):
            return {"sha": sha}
        if url.endswith("/pulls"):
            return [
                dict(
                    number=111,
                    merged_at="2026-12-28T00:00:00Z",
                    merge_commit_sha=sha,
                    base=dict(ref="main", repo=dict(id=1334256897)),
                )
            ]
        if url.endswith("/pulls/111"):
            return {"merged_by": {"id": c.OWNER}}
        raise AssertionError("unexpected lookup")

    monkeypatch.setattr(c, "api", api)
    monkeypatch.setattr(c, "target", lambda: None)
    return path, data


def test_explicit_owner_dispatch(grant_event):
    c.controller()


@pytest.mark.parametrize(
    "fault", ["owner", "rerun", "branch", "workflow", "pr", "unapproved", "self", "head", "sender"]
)
def test_dispatch_scope(grant_event, fault):
    path, data = grant_event
    if fault == "unapproved":
        data["inputs"]["authorize_installation"] = "false"
    elif fault == "self":
        data["inputs"]["reviewer_id"] = str(c.OWNER)
    elif fault == "sender":
        data["sender"]["id"] = 721
    else:
        key = {
            "owner": "GITHUB_ACTOR_ID",
            "rerun": "GITHUB_TRIGGERING_ACTOR",
            "branch": "GITHUB_REF",
            "workflow": "GITHUB_WORKFLOW_REF",
            "pr": "GITHUB_EVENT_NAME",
            "head": "GITHUB_WORKFLOW_SHA",
        }[fault]
        c.ENV[key] = "pull_request" if fault == "pr" else c.HEAD
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        c.controller()


def test_review_form_is_incomplete_by_default(packet):
    comments, keys = packet
    blank = c.review_template({"required_evidence": keys}, "test-id")
    comments[0]["body"] = "/install bundle " + json.dumps(blank)
    with pytest.raises(ValueError):
        decide(packet)


def test_owner_must_follow_review(packet):
    packet[0][1]["id"] = 1
    with pytest.raises(ValueError):
        decide(packet)


def test_duplicate_key_rejected(packet):
    packet[0][0]["body"] = packet[0][0]["body"].replace('"reason":', '"reason":"conflict","reason":', 1)
    with pytest.raises(ValueError):
        decide(packet)


def test_initial_template_requires_real_inspection(packet):
    form = c.review_template({"required_evidence": packet[1]}, "objective")
    review = form["independent-review/v2"]
    example = json.loads(packet[0][0]["body"].split(" ", 2)[2])["independent-review/v2"]
    assert review["freshContext"] is False
    assert review.keys() == example.keys()
    for key, value in review["basis"].items():
        if isinstance(value, dict):
            assert value.keys() == example["basis"][key].keys()


def test_expired_base_rejected(monkeypatch):
    def moved(path):
        if path.endswith("/pulls/734"):
            return {"state": "closed"}
        raise AssertionError("unexpected lookup")

    monkeypatch.setattr(c, "api", moved)
    with pytest.raises(ValueError):
        c.target()
