#!/usr/bin/env python3
"""Notifier for autotest results (JUnit XML aggregation)"""

import argparse
import sys
import os
from pathlib import Path
from typing import Dict, List, Tuple, Optional
from xml.etree import ElementTree as ET
import requests


def parse_junit_xml(filepath: Path) -> Dict[str, any]:
    try:
        tree = ET.parse(filepath)
        root = tree.getroot()
    except Exception as e:
        print(f"⚠️  Failed to parse {filepath}: {e}", file=sys.stderr)
        return {"tests": 0, "passed": 0, "failures": 0, "skipped": 0, "failed_tests": [], "file": filepath.name}

    total = failures_count = skipped = 0
    failed_tests = []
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
    return {"tests": total, "passed": passed, "failures": failures_count, "skipped": skipped, "failed_tests": failed_tests, "file": filepath.name}


def collect_reports(junit_dir: Path, pattern: str = "*.xml") -> List[Dict[str, any]]:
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
        if stats["tests"] > 0:
            reports.append(stats)
            print(f"   📄 {xml_file.name}: {stats['tests']} tests, {stats['passed']} passed, {stats['failures']} failed, {stats['skipped']} skipped")
        else:
            print(f"   ⚠️  Skipped {xml_file.name}: no tests found", file=sys.stderr)
    return reports


def format_message(aggregated: Dict[str, any], environment: str, pipeline_url: str, append_text: Optional[str] = None) -> str:
    total, passed, failed, skipped = aggregated["tests"], aggregated["passed"], aggregated["failures"], aggregated["skipped"]
    status_icon = "✅" if failed == 0 else "❌"
    lines = [f"{status_icon} *Autotest: {environment}*", "", f"Всего: {total}", f"✅ Успешно: {passed}", f"❌ С ошибкой: {failed}"]
    if skipped:
        lines.append(f"⏭️ Пропущено: {skipped}")
    lines.append("")
    if failed > 0:
        lines.append("*Неуспешные тесты:*")
        failed_list = aggregated["total_failed_tests"][:10]
        lines.extend(failed_list)
        remaining = len(aggregated["total_failed_tests"]) - 10
        if remaining > 0:
            lines.append(f"  ... и ещё {remaining}")
        lines.append("")
    lines.append(f"🔗 [Pipeline]({pipeline_url})")
    lines.append("")
    if append_text:
        lines.append(append_text)
    return "\n".join(lines)


def format_message_plain(aggregated: Dict[str, any], environment: str, pipeline_url: str, append_text: Optional[str] = None) -> str:
    total, passed, failed, skipped = aggregated["tests"], aggregated["passed"], aggregated["failures"], aggregated["skipped"]
    status_icon = "✅" if failed == 0 else "❌"
    lines = [f"{status_icon} Autotest: {environment}", "", f"Всего: {total}", f"Успешно: {passed}", f"С ошибкой: {failed}"]
    if skipped:
        lines.append(f"Пропущено: {skipped}")
    lines.append("")
    if failed > 0:
        lines.append("Неуспешные тесты:")
        failed_list = aggregated["total_failed_tests"][:10]
        lines.extend(failed_list)
        remaining = len(aggregated["total_failed_tests"]) - 10
        if remaining > 0:
            lines.append(f"  ... и ещё {remaining}")
        lines.append("")
    lines.append(f"Pipeline: {pipeline_url}")
    lines.append("")
    if append_text:
        lines.append(append_text.replace('*', '').replace('_', ''))
    return "\n".join(lines)


def send_telegram_message(token: str, chat_id: str, message: str, thread_id: Optional[str] = None) -> Tuple[bool, any]:
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {"chat_id": chat_id, "text": message, "parse_mode": "Markdown", "disable_web_page_preview": True}
    if thread_id:
        try:
            payload["message_thread_id"] = int(thread_id)
        except ValueError:
            print(f"⚠️  Invalid thread_id: {thread_id}, ignoring", file=sys.stderr)
    try:
        response = requests.post(url, data=payload, timeout=30)
        response.raise_for_status()
        return True, response.json()
    except requests.RequestException as e:
        return False, str(e)


def send_yandex_message(token: str, chat_id: Optional[str], login: Optional[str], message: str, thread_id: Optional[str] = None, reply_message_id: Optional[str] = None) -> Tuple[bool, any]:
    if not chat_id and not login:
        return False, "Either chat_id or login must be provided"
    url = "https://botapi.messenger.yandex.net/bot/v1/messages/sendText/"
    headers = {"Authorization": f"OAuth {token}", "Content-Type": "application/json"}
    payload = {"text": message, "disable_notification": False, "disable_web_page_preview": True}
    if chat_id:
        payload["chat_id"] = chat_id
    if login:
        payload["login"] = login
    if thread_id:
        try:
            payload["thread_id"] = int(thread_id)
        except ValueError:
            print(f"⚠️  Invalid thread_id: {thread_id}, ignoring", file=sys.stderr)
    if reply_message_id:
        try:
            payload["reply_message_id"] = int(reply_message_id)
        except ValueError:
            print(f"⚠️  Invalid reply_message_id: {reply_message_id}, ignoring", file=sys.stderr)
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=30)
        response.raise_for_status()
        result = response.json()
        if result.get("ok"):
            return True, result
        return False, result.get("description", "Unknown error")
    except requests.RequestException as e:
        return False, str(e)


def is_channel_enabled(env_var: str) -> bool:
    val = os.getenv(env_var, "").lower()
    return val in ("1", "true", "yes", "on")


def main():
    parser = argparse.ArgumentParser(description="Send autotest summary to Telegram and/or Yandex Messenger.")
    parser.add_argument('--junit-dir', default='.', help='Directory with JUnit XML reports')
    parser.add_argument('--pattern', default='*.xml', help='Glob pattern for XML files')
    parser.add_argument('--telegram-token', help='Telegram bot token')
    parser.add_argument('--telegram-chat', help='Telegram chat ID')
    parser.add_argument('--telegram-thread', help='Telegram message_thread_id')
    parser.add_argument('--yandex-token', help='Yandex bot OAuth token')
    parser.add_argument('--yandex-chat', help='Yandex chat ID')
    parser.add_argument('--yandex-login', help='Yandex user login')
    parser.add_argument('--yandex-thread', help='Yandex thread ID')
    parser.add_argument('--yandex-reply', help='Yandex reply_message_id')
    parser.add_argument('--pipeline-url', required=True, help='Pipeline URL')
    parser.add_argument('--env', default='unknown', help='Environment name')
    parser.add_argument('--append', default='', help='Additional text')
    parser.add_argument('--dry-run', action='store_true', help='Print message without sending')
    args = parser.parse_args()

    if not args.telegram_token:
        args.telegram_token = os.getenv('TELEGRAM_BOT_TOKEN')
    if not args.telegram_chat:
        args.telegram_chat = os.getenv('TELEGRAM_CHAT_ID')
    if not args.telegram_thread:
        args.telegram_thread = os.getenv('TELEGRAM_THREAD_ID')
    if not args.yandex_token:
        args.yandex_token = os.getenv('YANDEX_BOT_TOKEN')
    if not args.yandex_chat:
        args.yandex_chat = os.getenv('YANDEX_CHAT_ID')
    if not args.yandex_login:
        args.yandex_login = os.getenv('YANDEX_LOGIN')
    if not args.yandex_thread:
        args.yandex_thread = os.getenv('YANDEX_THREAD_ID')
    if not args.yandex_reply:
        args.yandex_reply = os.getenv('YANDEX_REPLY_MESSAGE_ID')

    junit_dir = Path(args.junit_dir).resolve()
    reports = collect_reports(junit_dir, pattern=args.pattern)
    if not reports:
        print("❌ No test reports found or parsed", file=sys.stderr)
        sys.exit(1)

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

    print(f"\n📊 Aggregated stats:")
    print(f"   Total:  {aggregated['tests']}")
    print(f"   Passed: {aggregated['passed']}")
    print(f"   Failed: {aggregated['failures']}")
    print(f"   Skipped: {aggregated['skipped']}")

    message_telegram = format_message(aggregated, args.env, args.pipeline_url, args.append)
    message_yandex = format_message_plain(aggregated, args.env, args.pipeline_url, args.append)

    if args.dry_run:
        print("\n💡 Dry-run mode: not sending")
        print("\n📨 Prepared Telegram message (Markdown):")
        print("-" * 60)
        print(message_telegram)
        print("-" * 60)
        print("\n📨 Prepared Yandex message (plain):")
        print("-" * 60)
        print(message_yandex)
        print("-" * 60)
        return

    sent_to_any = False
    exit_code = 0

    if is_channel_enabled('TELEGRAM_ENABLED'):
        if not args.telegram_token or not args.telegram_chat:
            print("❌ Telegram enabled but missing token or chat_id", file=sys.stderr)
            exit_code = 1
        else:
            print(f"\n📤 Sending to Telegram...")
            success, resp = send_telegram_message(args.telegram_token, args.telegram_chat, message_telegram, args.telegram_thread)
            if success:
                msg_id = resp.get('result', {}).get('message_id')
                print(f"✅ Telegram sent (ID: {msg_id})")
                sent_to_any = True
            else:
                print(f"❌ Telegram failed: {resp}", file=sys.stderr)
                exit_code = 1

    if is_channel_enabled('YAMESSENGER_ENABLED'):
        if not args.yandex_token or not (args.yandex_chat or args.yandex_login):
            print("❌ Yandex enabled but missing token or chat_id/login", file=sys.stderr)
            exit_code = 1
        else:
            print(f"\n📤 Sending to Yandex Messenger...")
            success, resp = send_yandex_message(args.yandex_token, args.yandex_chat, args.yandex_login, message_yandex, args.yandex_thread, args.yandex_reply)
            if success:
                msg_id = resp.get('message_id')
                print(f"✅ Yandex sent (ID: {msg_id})")
                sent_to_any = True
            else:
                print(f"❌ Yandex failed: {resp}", file=sys.stderr)
                exit_code = 1

    if not sent_to_any:
        print("❌ No messages sent to any channel", file=sys.stderr)
        exit_code = 1

    sys.exit(exit_code)


if __name__ == "__main__":
    main()