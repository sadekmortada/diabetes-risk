"""Wait for a deployment to be ready, then check a real prediction and the served model version.

    python scripts/smoke_test.py --url http://localhost:8000 --expect-version smoke
    python scripts/smoke_test.py --url "$PRODUCTION_URL" --expect-version 2 --expect-git-sha "$GITHUB_SHA"

Without --expect-version (first deploy, before any model is approved) it only checks that
the new code is up.
"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

SAMPLE = Path(__file__).resolve().parent.parent / "samples" / "high_risk.json"


def get_json(url, data=None):
    request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, {}
    except (urllib.error.URLError, TimeoutError, ConnectionError):
        return None, {}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--expect-version", help="omit before the first champion exists")
    parser.add_argument("--expect-git-sha")
    parser.add_argument("--timeout", type=int, default=600, help="seconds to wait for readiness")
    args = parser.parse_args()
    base = args.url.rstrip("/")

    deadline = time.monotonic() + args.timeout
    if not args.expect_version:
        while True:
            status, info = get_json(f"{base}/health")
            if status == 200 and info.get("app_git_sha") == (args.expect_git_sha or info.get("app_git_sha")):
                print(f"Code is live ({info.get('app_git_sha')}); no approved model to check yet")
                return
            if time.monotonic() > deadline:
                sys.exit(f"Not up in time: status={status} info={info}")
            print(f"waiting: status={status} sha={info.get('app_git_sha')}")
            time.sleep(10)

    while True:
        status, info = get_json(f"{base}/model-info")
        version_ok = status == 200 and info.get("model_version") == args.expect_version
        sha_ok = not args.expect_git_sha or info.get("app_git_sha") == args.expect_git_sha
        if version_ok and sha_ok:
            break
        if time.monotonic() > deadline:
            sys.exit(f"Not ready in time: status={status} info={info}")
        print(f"waiting: status={status} version={info.get('model_version')} sha={info.get('app_git_sha')}")
        time.sleep(10)

    status, body = get_json(f"{base}/predict", data=SAMPLE.read_bytes())
    if status != 200 or not 0 <= body.get("probability", -1) <= 1:
        sys.exit(f"Prediction failed: status={status} body={body}")
    if body.get("model_version") != args.expect_version:
        sys.exit(f"Wrong model served: {body.get('model_version')} != {args.expect_version}")
    print(f"Smoke test passed: model version {body['model_version']}, probability {body['probability']:.3f}")


if __name__ == "__main__":
    main()
