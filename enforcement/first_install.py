"""One installation only. Run from the reviewed process repository, never the participant."""

from contextlib import contextmanager
import hashlib
import json
import os
import re
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile

from engineering_process.evidence import _verify_readiness, evidence_id, make_attestation
from engineering_process.evidence_generation import _execute_validation
from engineering_process.io import load_json, load_yaml
from engineering_process.paths import policy_root, schemas_root

SITE = "suyog19/suyog19.github.io"
SOURCE = "suyog19/software-engineering-process"
BASE = "dc5fe134884ea042e63a1b26158fcc0a77909d20"
HEAD = "043e40980a4c6f0bbcef07b31ebf3ce2d0a85eb3"
PIN = "3f84b57d94f1785186c0678016e10868a5183767"
OWNER = 52341557
PATH = ".github/workflows/first-install.yml"
ROOT = Path(__file__).resolve().parents[1]
SITE_ROOT = ROOT / "participant"
ENV = os.environ
BUNDLE = Path(ENV.get("RUNNER_TEMP", ".")) / "objective"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def api(path):
    return json.loads(subprocess.check_output(["gh", "api", "repos/" + path], encoding="utf-8"))


def target():
    pr = api(SITE + "/pulls/734")
    require(
        pr["state"] == "open"
        and not pr["draft"]
        and pr["number"] == 734
        and pr["base"]["ref"] == "dev"
        and pr["base"]["sha"] == BASE
        and pr["head"]["sha"] == HEAD
        and pr["head"]["repo"]["id"] == pr["base"]["repo"]["id"] == 838659619
        and pr["base"]["repo"]["full_name"] == SITE
        and pr["base"]["repo"]["owner"]["id"] == OWNER
        and pr["user"]["id"] == OWNER,
        "Stale or unauthorized installation",
    )
    require(api(SITE + "/git/ref/heads/dev")["object"]["sha"] == BASE, "Moved dev branch")
    runs = api(SITE + "/commits/" + HEAD + "/check-runs?per_page=100")
    checks = [run for run in runs["check_runs"] if run["app"]["id"] == 15368]
    require(
        sum(item["name"] == "validate" for item in checks) >= 7
        and len(runs["check_runs"]) == runs["total_count"]
        and {"adapter", "engineering-process", "validate", "browser-regression", "public-seo"}
        <= {item["name"] for item in checks}
        and all(
            item["head_sha"] == HEAD
            and item["conclusion"] == ("skipped" if item["name"] in ("validation", "readiness") else "success")
            for item in checks
        ),
        "Existing PR checks incomplete or failed",
    )


def controller():
    event = load_json(Path(ENV["GITHUB_EVENT_PATH"]))
    require(
        event["sender"]["id"] == OWNER
        and event["inputs"]["authorize_installation"] == "true"
        and event["repository"]["full_name"] == SOURCE
        and event["inputs"]["reviewer_id"].isdecimal()
        and int(event["inputs"]["reviewer_id"]) not in (0, OWNER),
        "Explicit installation grant required",
    )
    sha = ENV["GITHUB_SHA"]
    require(
        re.fullmatch("[0-9a-f]{40}", sha)
        and ENV["GITHUB_ACTIONS"] == "true"
        and ENV["GITHUB_REPOSITORY"] == SOURCE
        and ENV["GITHUB_EVENT_NAME"] == "workflow_dispatch"
        and ENV["GITHUB_WORKFLOW_REF"] == f"{SOURCE}/{PATH}@refs/heads/main"
        and ENV["GITHUB_REF"] == "refs/heads/main"
        and ENV["GITHUB_WORKFLOW_SHA"] == sha
        and sha not in (HEAD, BASE)
        and ENV["GITHUB_ACTOR_ID"] == str(OWNER)
        and ENV["GITHUB_JOB"] in ("validation", "readiness")
        and ENV["GITHUB_TRIGGERING_ACTOR"] == ENV["GITHUB_ACTOR"]
        and api(SOURCE + "/commits/main")["sha"] == sha,
        "Only the maintainer's current controller",
    )
    # The owner must have merged the controller and started this exact run.
    merges = api(SOURCE + "/commits/" + sha + "/pulls")
    require(
        any(
            p["merged_at"]
            and p["merge_commit_sha"] == sha
            and p["base"]["ref"] == "main"
            and p["base"]["repo"]["id"] == 1334256897
            and api(SOURCE + "/pulls/" + str(p["number"]))["merged_by"]["id"] == OWNER
            for p in merges
        ),
        "Maintainer merge required",
    )
    target()


def checkout():
    for folder, repo, revision in ((ROOT / "locked", SOURCE, PIN), (SITE_ROOT, SITE, BASE)):
        subprocess.run(["git", "init", "-q", str(folder)], check=True)
        refs = [revision]
        if repo == SITE:
            refs.append("refs/pull/734/head:refs/heads/installation")
        subprocess.run(
            ["git", "fetch", "--no-tags", "https://github.com/" + repo + ".git", *refs], cwd=folder, check=True
        )
        subprocess.run(["git", "checkout", "--detach", revision], cwd=folder, check=True)


def git(*args):
    return subprocess.check_output(["git", *args], text=True, cwd=SITE_ROOT).strip()


def plan():
    manifest = load_yaml(SITE_ROOT / ".engineering/process.yaml")
    require(
        git("rev-parse", "HEAD") == BASE
        and git("merge-base", BASE, HEAD) == BASE
        and not git("status", "--porcelain")
        and manifest["repository"] == {"name": SITE}
        and manifest["process"]["revision"] == PIN
        and manifest["process"]["source"] == SOURCE
        and manifest["adapters"]["github"]["protected_branch"] == "dev",
        "Wrong accepted checkout",
    )
    require(
        subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT / "locked", text=True).strip() == PIN,
        "Wrong runtime",
    )
    # Use the accepted participant runtime for both commands, outside the proposed checkout.
    env = dict(ENV, PYTHONPATH=str(ROOT / "locked" / "src"))

    def process(*args):
        subprocess.run(
            [sys.executable, "-m", "engineering_process.cli", *args],
            cwd=SITE_ROOT,
            env=env,
            check=True,
            stdout=subprocess.DEVNULL,
        )

    process("validate", "--runtime-revision", PIN)
    with tempfile.TemporaryDirectory() as tmp:
        output = Path(tmp) / "plan.json"
        process(
            "evaluate",
            "--base",
            BASE,
            "--head",
            HEAD,
            "--output",
            str(output),
            "--rationale",
            "First dev CI producer and review authorization change the trust boundary",
        )
        rules = load_json(output)
    diff = rules["classification"]
    require(
        diff["delivery_profile"] == "Protected"
        and not diff["protected_ambiguity"]
        and diff["input_trust"] == "trusted-git-diff"
        and diff["base_revision"] == BASE
        and diff["target_revision"] == HEAD
        and rules["repository"] == manifest["repository"]
        and rules["process"] == manifest["process"],
        "Unexpected obligation set",
    )
    return manifest, rules


def workflow(job):
    return dict(
        repository=SOURCE,
        workflow_path=PATH,
        workflow_ref=ENV["GITHUB_WORKFLOW_SHA"],
        run_id=ENV["GITHUB_RUN_ID"],
        run_attempt="1" if job == "validation" else ENV["GITHUB_RUN_ATTEMPT"],
        job=job,
        event="workflow_dispatch",
        ref_protected=ENV.get("GITHUB_REF_PROTECTED") == "true",
    )


def check_installation(rules, repository, record, sha):
    job = "validation" if record["producer_class"] == "trusted-ci" else "readiness"
    meta = workflow(job)
    require(
        re.fullmatch("[a-f0-9]{40}", meta["workflow_ref"])
        and meta["workflow_ref"] not in (BASE, HEAD)
        and repository == SITE
        and sha == HEAD
        and rules["classification"]["base_revision"] == BASE
        and rules["process"]["revision"] == PIN
        and rules["repository"] == {"name": SITE}
        and rules["adapter_mapping"]["protected_branch"] == "dev"
        and record["workflow_repository"] == SOURCE
        and record["repository"] == SITE
        and all(record[k] == v for k, v in meta.items() if k != "repository"),
        "Producer outside first-install grant",
    )


def statement(kind, verdict, identity, context, **extra):
    types = load_yaml(policy_root() / "evidence/predicate-types.yaml")
    return make_attestation(
        SITE,
        HEAD,
        kind,
        "1.6.0",
        PIN,
        types[kind]["capability"],
        verdict,
        identity,
        context,
        "implementation:" + HEAD,
        kind == "independent-review/v2",
        extra,
    )


def fingerprint():
    return evidence_id({p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in BUNDLE.iterdir()})


@contextmanager
def validation_source(head, commands):
    """The runner owns the plan, attestation, Actions outputs and logs.

    Only the two fixed command entry points run as the unprivileged test
    account. Do not expose the controller checkout, Git config or runner
    environment to child commands as writable inputs.
    """
    # Files created by nobody may only be removable by the hosted VM cleanup.
    runtimes = {"python": sys.executable, "node": shutil.which("node")}
    for item in commands:
        require(shlex.split(item["command"])[0] in runtimes, "Unapproved validation executable")
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="site-checks-", ignore_cleanup_errors=True) as tmp:
        stage = Path(tmp)
        stage.chmod(0o755)
        target = stage / "source"
        subprocess.run(
            ["git", "clone", "--quiet", "--no-hardlinks", "--no-checkout", str(SITE_ROOT), str(target)],
            check=True,
        )
        subprocess.run(["git", "checkout", "--quiet", "--detach", head], cwd=target, check=True)
        require(git("-C", str(target), "rev-parse", "HEAD") == head, "Wrong test checkout")
        # Keep the checkout and Git metadata immutable to the test account.
        subprocess.run(["chmod", "-R", "go-w", str(target)], check=True)
        scratch = stage / "scratch"
        scratch.mkdir()
        subprocess.run(["sudo", "-n", "chown", "nobody", str(scratch)], check=True)
        for name, executable in runtimes.items():
            require(executable and os.path.isabs(executable), "Missing " + name)
            launcher = stage / name
            launcher.write_text(
                "#!/bin/sh\nexec /usr/bin/sudo -n -u nobody -- /usr/bin/env -i "
                f'HOME={scratch} TMPDIR={scratch} PYTHONDONTWRITEBYTECODE=1 PATH=/usr/bin:/bin LANG=C.UTF-8 {shlex.quote(executable)} "$@"\n'
            )
            launcher.chmod(0o755)
        original = ENV["PATH"]
        try:
            ENV["PATH"] = str(stage)
            yield target
        finally:
            ENV["PATH"] = original


def validate():
    require(
        ENV["GITHUB_JOB"] == "validation" and ENV["GITHUB_RUN_ATTEMPT"] == "1",
        "Start a new dispatch for new validation",
    )
    manifest, rules = plan()
    BUNDLE.mkdir()
    classification = statement(
        "classification/v1",
        "pass",
        "github-actions",
        ENV["GITHUB_RUN_ID"],
        classification=rules["classification"],
    )
    with validation_source(HEAD, rules["validation_commands"]) as source:
        tests, _ = _execute_validation(source, manifest, rules, HEAD, BUNDLE, workflow("validation"))
    require(tests["predicate"]["verdict"] == "pass", "Inspect failed validation")
    for name, data in (("classification", classification), ("tests", tests), ("rules", rules)):
        (BUNDLE / (name + ".json")).write_text(json.dumps(data, sort_keys=True))
    with open(ENV["GITHUB_OUTPUT"], "a") as out:
        print("digest=" + fingerprint(), file=out)
    print("/install", fingerprint(), json.dumps(review_template(rules, evidence_id(tests))))
    print("Bundle", fingerprint(), "Test ID", evidence_id(tests), "Required", rules["required_evidence"])


def review_template(rules, test_id):
    decisions = {
        key: {"verdict": "", "reason": ""}
        for key in rules["required_evidence"]
        if key not in ("human-approval/v1", "classification/v1", "test-result/v2")
    }
    decisions["independent-review/v2"].update(
        freshContext=False,
        findings=[],
        residualRisk=[],
        basis={
            "issue": {"reference": SITE + "#733", "acceptanceCriteriaReviewed": False},
            "fullDiff": {"inspected": False, "base": BASE, "head": HEAD},
            "validation": {"examined": False, "evidenceIds": [test_id]},
            "context": {"applicableContextReviewed": False, "paths": []},
            "counterexamples": {"searched": False, "scenarios": []},
            "editedChange": None,
            "unverifiedAreas": [],
        },
    )
    return decisions


def decisions(comments, required, digest, test_id, reviewer, validation_finished):
    require(reviewer > 0 and reviewer != OWNER, "Owner cannot review implementation")
    prefix = "/install " + digest + " "
    selected = {}
    review_id = None

    def unique(pairs):
        require(len(dict(pairs)) == len(pairs), "Duplicate verdict field")
        return dict(pairs)

    for item in comments:
        if item["user"]["id"] not in (OWNER, reviewer) or not item["body"].startswith(prefix):
            continue
        require(
            item["created_at"] == item["updated_at"]
            and item["created_at"] > validation_finished
            and item["user"]["type"] in ("User", "Bot"),
            "Edited or premature decision",
        )
        if item["user"]["id"] == OWNER:
            require(
                item["user"]["type"] == "User"
                and review_id is not None
                and set(selected) == required - {"human-approval/v1"}
                and item["body"] == prefix + "approve dev " + HEAD + " " + str(review_id),
                "Owner must accept this exact review after validation",
            )
            require(item["id"] > review_id, "Owner acceptance must follow independent review")
            selected["human-approval/v1"] = (item, {"verdict": "approved", "reason": item["body"]})
            continue
        if item["user"]["type"] == "Bot":
            require(
                reviewer == 199175422 and (item.get("performed_via_github_app") or {}).get("id") == 1144995,
                "Expected the independently authorized review app",
            )
        data = json.loads(item["body"][len(prefix) :], object_pairs_hook=unique)
        require(set(data) == required - {"human-approval/v1"} and not selected, "Unexpected reviewer decisions")
        review_id = item["id"]
        review = data["independent-review/v2"]
        basis = review["basis"]
        require(
            review["freshContext"] is True
            and basis["editedChange"] is False
            and basis["issue"]["reference"] == SITE + "#733"
            and basis["fullDiff"]["base"] == BASE
            and basis["fullDiff"]["head"] == HEAD
            and basis["validation"]["evidenceIds"] == [test_id]
            and basis["context"]["paths"]
            and basis["counterexamples"]["scenarios"]
            and not basis["unverifiedAreas"]
            and not any(f["blocking"] for f in review["findings"]),
            "Incomplete independent review",
        )
        for key, decision in data.items():
            require(isinstance(decision["reason"], str) and decision["reason"].strip(), "Explain each verdict")
            selected[key] = item, decision
    if review_id and "human-approval/v1" not in selected:
        print("Maintainer decision on issue 30:", prefix + "approve dev " + HEAD + " " + str(review_id))
    require(set(selected) == required, "Waiting for independent review and owner acceptance")
    return selected


def join():
    require(ENV["GITHUB_JOB"] == "readiness", "Require separate verification job")
    controller()
    _, rules = plan()
    require(
        ENV["GITHUB_RUN_ATTEMPT"] != "1"
        and fingerprint() == ENV["DIGEST"]
        and rules == load_json(BUNDLE / "rules.json"),
        "Changed bundle or obligations",
    )
    classification = load_json(BUNDLE / "classification.json")
    tests = load_json(BUNDLE / "tests.json")
    require(
        classification["predicate"]["classification"] == rules["classification"]
        and classification["predicateType"].endswith("/classification/v1")
        and tests["predicateType"].endswith("/test-result/v2")
        and tests["predicate"]["validation"]["workflow"] == workflow("validation"),
        "Wrong objective records",
    )
    run = SOURCE + "/actions/runs/" + ENV["GITHUB_RUN_ID"]
    jobs = api(run + "/attempts/1/jobs")
    (objective,) = [j for j in jobs["jobs"] if j["name"] == "validation"]
    artifact = api(SOURCE + "/actions/artifacts/" + ENV["ARTIFACT"])
    require(
        artifact["expires_at"]
        and objective["conclusion"] == "success"
        and objective["head_sha"] == ENV["GITHUB_SHA"]
        and not artifact["expired"]
        and artifact["name"] == "objective-" + ENV["GITHUB_RUN_ID"]
        and str(artifact["workflow_run"]["id"]) == ENV["GITHUB_RUN_ID"]
        and artifact["workflow_run"]["head_sha"] == ENV["GITHUB_SHA"],
        "Unverified validation job or artifact",
    )
    reviewer = int(load_json(Path(ENV["GITHUB_EVENT_PATH"]))["inputs"]["reviewer_id"])
    commits = api(SITE + "/pulls/734/commits?per_page=100")
    require(
        len(commits) == api(SITE + "/pulls/734")["commits"]
        and commits[-1]["sha"] == HEAD
        and all(c[role] and c[role]["id"] != reviewer for c in commits for role in ("author", "committer")),
        "Reviewer contributed or authorship unavailable",
    )
    comments = api(SOURCE + "/issues/30/comments?per_page=100")
    require(len(comments) < 100, "Incomplete comment history")
    required = set(rules["required_evidence"]) - {"classification/v1", "test-result/v2"}
    selected = decisions(
        comments, required, ENV["DIGEST"], evidence_id(tests), reviewer, objective["completed_at"]
    )
    statements, index = [], {}

    def add(att, role, job, **fields):
        meta = workflow(job)
        meta["workflow_repository"] = meta.pop("repository")
        index[evidence_id(att)] = dict(
            **meta,
            **fields,
            platform="github",
            producer_class=role,
            authorization="verified",
            repository=SITE,
            target_revision=HEAD,
            bundle=ENV["DIGEST"],
            trust_level="trusted" if role == "trusted-ci" else "authenticated",
            capability=att["predicate"]["capability"],
            expires_at=artifact["expires_at"],
            objective_artifact_id=artifact["id"],
        )
        statements.append(att)

    add(classification, "trusted-ci", "validation", artifact_id=artifact["id"])
    add(
        tests,
        "trusted-ci",
        "validation",
        artifact_id=artifact["id"],
        artifact_digests={
            r["log"]["name"]: r["log"]["sha256"] for r in tests["predicate"]["validation"]["runs"]
        },
    )
    for key, (item, decision) in selected.items():
        extra = {"reason": decision["reason"]}
        if key == "independent-review/v2":
            extra.update(
                reviewBasis=decision["basis"],
                findings=decision["findings"],
                residualRisk=decision["residualRisk"],
            )
        actor = item["user"]
        role = (
            "product-owner"
            if actor["id"] == OWNER
            else ("authorized-agent" if actor["type"] == "Bot" else "authorized-human")
        )
        att = statement(key, decision["verdict"], actor["login"], item["html_url"], **extra)
        add(
            att,
            role,
            "readiness",
            actor_id=actor["id"],
            comment=item["html_url"],
            comment_id=item["id"],
            created_at=item["created_at"],
            body_sha256=hashlib.sha256(item["body"].encode()).hexdigest(),
        )
    result = _verify_readiness(
        rules,
        statements,
        load_json(schemas_root() / "evidence.schema.json"),
        HEAD,
        index,
        BUNDLE,
        check_installation,
    )
    require(result["ready"], "Missing or failed evidence")
    controller()
    # Re-read decisions to catch withdrawals and edits during verification.
    final = api(SOURCE + "/issues/30/comments?per_page=100")
    require(
        len(final) < 100
        and decisions(final, required, ENV["DIGEST"], evidence_id(tests), reviewer, objective["completed_at"])
        == selected,
        "Decisions changed during review",
    )
    report = BUNDLE.parent / "installation.json"
    report.write_text(
        json.dumps(
            {
                "run": ENV["GITHUB_RUN_ID"],
                "attempt": ENV["GITHUB_RUN_ATTEMPT"],
                "objective": artifact["id"],
                "digest": ENV["DIGEST"],
                "decisions": [selected[key][0] for key in ("independent-review/v2", "human-approval/v1")],
                "base": BASE,
                "head": HEAD,
                "process": PIN,
                "controller": ENV["GITHUB_SHA"],
                "result": result,
                "statements": statements,
                "transport": index,
            },
            indent=2,
        )
    )

    with open(ENV["GITHUB_OUTPUT"], "a") as out:
        print("report=" + hashlib.sha256(report.read_bytes()).hexdigest(), file=out)


if __name__ == "__main__":
    {"checkout": checkout, "controller": controller, "validate": validate, "join": join}[sys.argv[1]]()
