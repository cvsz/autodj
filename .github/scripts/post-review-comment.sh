#!/usr/bin/env bash
# Legacy command retained for callers. It emits a local report only, never
# comments, creates a review, impersonates a reviewer or writes to GitHub.
# Usage: post-review-comment.sh <pr_number> <audit_result> <auto_approve_safe> <repo>
set -euo pipefail

PR_NUMBER="${1:?missing PR number}"
AUDIT_RESULT="${2:?missing audit result}"
: "${3:?missing legacy flag}"
REPO="${4:?missing repo}"
if [[ ! "$PR_NUMBER" =~ ^[1-9][0-9]*$ ]]; then
  echo "Invalid PR number" >&2
  exit 1
fi
if [[ "$AUDIT_RESULT" != "PASSED" && "$AUDIT_RESULT" != "FAILED" ]]; then
  echo "Unknown audit result" >&2
  exit 1
fi
printf 'Automated audit report: %s PR %s: %s\n' "$REPO" "$PR_NUMBER" "$AUDIT_RESULT"
echo "Report only; independent human review is required."
[[ "$AUDIT_RESULT" == "PASSED" ]]
