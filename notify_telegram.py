#!/usr/bin/env python3
"""
Telegram notifier for autotest results (JUnit XML aggregation)

Sends formatted summary to Telegram chat after test pipeline completion.
"""

import argparse
import sys
from pathlib import Path
from typing import Dict, List, Tuple, Optional
from xml.etree import ElementTree as ET

import requests


def parse_junit_xml(filepath: Path) -> Dict[str, any]:
    """
    Parse JUnit XML by counting <testcase> elements directly.
    This avoids double-counting when testsuites are nested.
    """
    try:
        tree = ET.parse(filepath)
        root = tree.getroot()
    except Exception as e:
        print(f"⚠️  Failed to parse {filepath}: {e}", file=sys.stderr)
        return {
            "tests": 0,
            "passed": 0,
            "failures": 0,
            "skipped": 0,
            "failed_tests": [],
            "file": filepath.name,
        }

    total = 0
    failures_count = 0
    skipped = 0
    failed_tests = []

    # Count all testcase elements directly (handles nested suites correctly)
    for testcase in root.findall('.//testcase'):
        total += 1
        has_failure = testcase.find('failure') is not None
        has_error = testcase.find('error') is not None
        has_skipped = testcase.find('skipped') is not None

        if has_failure or has_error:
            failures_count += 1
            name = testcase.get('name', '')
            classname = testcase.get('classname', '')
            full = f"{classname}::{name}" if classname else name
            failed_tests.append(f'• "{full}"')
        if has_skipped:
            skipped += 1

    passed = total - failures_count - skipped
    return {
        "tests": total,
        "passed": passed,
        "failures": failures_count,
        "skipped": skipped,
        "failed_tests": failed_tests,
        "file": filepath.name,
    }


def collect_reports(junit_dir: Path, pattern: str = "*.xml") -> List[Dict[str, any]]:
    """
    Recursively find all JUnit XML files matching pattern and parse them.

    Args:
        junit_dir: Directory to search in
        pattern: Glob pattern for XML files (default: "*.xml" to find all XML)
    """
    reports = []
    if not junit_dir.exists():
        print(f"❌ Directory not found: {junit_dir}", file=sys.stderr)
        return reports

    xml_files = list(junit_dir.rglob(pattern))
    if not xml_files:
        print(f"⚠️  No XML files found in {junit_dir} (pattern: {pattern})", file=sys.stderr)
        return reports

    print(f"🔍 Found {len(xml_files)} XML file(s) matching pattern '{pattern}'")
    for xml_file in xml_files:
        stats = parse_junit_xml(xml_file)
        if stats["tests"] > 0:  # Only include if it has tests
            reports.append(stats)
            print(f"   📄 {xml_file.name}: {stats['tests']} tests, {stats['passed']} passed, {stats['failures']} failed, {stats['skipped']} skipped")
        else:
            print(f"   ⚠️  Skipped {xml_file.name}: no tests found", file=sys.stderr)

    return reports


def format_message(aggregated: Dict[str, any], environment: str, pipeline_url: str) -> str:
    """
    Format notification message for Telegram (Markdown parse mode).
    """
    total = aggregated["tests"]
    passed = aggregated["passed"]
    failed = aggregated["failures"]
    skipped = aggregated["skipped"]

    status_icon = "✅" if failed == 0 else "❌"

    lines = [
        f"{status_icon} *Autotest: {environment}*",
        "",
        f"Всего: {total}",
        f"✅ Успешно: {passed}",
        f"❌ С ошибкой: {failed}",
    ]
    if skipped:
        lines.append(f"⏭️ Пропущено: {skipped}")
    lines.append("")

    if failed > 0:
        lines.append("*Провальные тесты:*")
        failed_list = aggregated["total_failed_tests"][:10]
        for ft in failed_list:
            lines.append(ft)
        remaining = len(aggregated["total_failed_tests"]) - len(failed_list)
        if remaining > 0:
            lines.append(f"  ... и encore {remaining}")
        lines.append("")

    lines.append(f"🔗 [Pipeline]({pipeline_url})")
    lines.append("")
    lines.append("#autotests")

    return "\n".join(lines)

def send_telegram_message(
    token: str,
    chat_id: str,
    message: str,
    topic_id: Optional[str] = None,
) -> Tuple[bool, any]:
    """Send message to Telegram chat."""
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": message,
        "parse_mode": "Markdown",
        "disable_web_page_preview": True,
    }
    if topic_id:
        try:
            payload["message_thread_id"] = int(topic_id)
        except ValueError:
            print(f"⚠️  Invalid topic_id: {topic_id}, ignoring", file=sys.stderr)

    try:
        response = requests.post(url, data=payload, timeout=30)
        response.raise_for_status()
        return True, response.json()
    except requests.RequestException as e:
        return False, str(e)


def main():
    parser = argparse.ArgumentParser(
        description="Send autotest summary from JUnit XML reports to Telegram chat. "
                    "Aggregates statistics from all found XML files and sends formatted notification.",
        epilog="""
Examples:
  # Dry-run to see what would be sent
  %(prog)s --junit-dir ./artifacts --telegram-token "$TELEGRAM_BOT_TOKEN" \\
           --telegram-chat "$TELEGRAM_CHAT_ID" --pipeline-url "$CI_PIPELINE_URL" \\
           --env "Deploy in DEV" --dry-run

  # Send actual notification
  %(prog)s --junit-dir . --telegram-token "123:ABC" --telegram-chat "-100123456" \\
           --pipeline-url "https://gitlab.example.com/pipeline/123" --env "Pre-prod"

  # Find only specific report files
  %(prog)s --junit-dir . --pattern "*report.xml" --env "Nightly"
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        '--junit-dir',
        default='.',
        help='Directory containing JUnit XML reports (default: current directory)'
    )
    parser.add_argument(
        '--pattern',
        default='*.xml',
        help='Glob pattern to find XML files (default: "*.xml" to match all XML)'
    )
    parser.add_argument(
        '--telegram-token',
        required=True,
        help='Telegram bot token (from @BotFather)'
    )
    parser.add_argument(
        '--telegram-chat',
        required=True,
        help='Telegram chat ID (numeric)'
    )
    parser.add_argument(
        '--telegram-topic',
        default='',
        help='Telegram topic ID for forum groups (optional)'
    )
    parser.add_argument(
        '--pipeline-url',
        required=True,
        help='Pipeline URL (GitLab CI pipeline link)'
    )
    parser.add_argument(
        '--env',
        default='unknown',
        help='Environment name (Deploy in DEV, Pre-prod, Post-prod, Nightly DEV, etc.)'
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Print message but do not send to Telegram (for testing)'
    )

    args = parser.parse_args()

    # Collect and parse reports
    junit_dir = Path(args.junit_dir).resolve()
    reports = collect_reports(junit_dir, pattern=args.pattern)
    if not reports:
        print("❌ No test reports found or parsed", file=sys.stderr)
        sys.exit(1)

    # Aggregate statistics
    aggregated = {
        "tests": sum(r["tests"] for r in reports),
        "passed": sum(r["passed"] for r in reports),
        "failures": sum(r["failures"] for r in reports),
        "skipped": sum(r["skipped"] for r in reports),
        "total_failed_tests": [],
        "total_time": 0.0,
    }
    for r in reports:
        aggregated["total_failed_tests"].extend(r["failed_tests"])

    total = aggregated["tests"]
    passed = aggregated["passed"]
    failed = aggregated["failures"]
    skipped = aggregated["skipped"]

    print(f"\n📊 Aggregated stats:")
    print(f"   Total:  {total}")
    print(f"   Passed: {passed}")
    print(f"   Failed: {failed}")
    print(f"   Skipped: {skipped}")
    print(f"   Failures list: {len(aggregated['total_failed_tests'])} unique failures")


    # Format message
    message = format_message(
        aggregated=aggregated,
        environment=args.env,
        pipeline_url=args.pipeline_url,
    )

    print("\n📨 Prepared Telegram message:")
    print("-" * 60)
    print(message)
    print("-" * 60)

    if args.dry_run:
        print("\n💡 Dry-run mode: not sending to Telegram")
        return

    # Send to Telegram
    print(f"\n📤 Sending to Telegram chat {args.telegram_chat}...")
    success, resp = send_telegram_message(
        token=args.telegram_token,
        chat_id=args.telegram_chat,
        message=message,
        topic_id=args.telegram_topic,
    )

    if success:
        print(f"✅ Message sent successfully! Message ID: {resp.get('result', {}).get('message_id')}")
    else:
        print(f"❌ Failed to send: {resp}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
