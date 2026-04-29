from __future__ import annotations
from collections import defaultdict
from datetime import date, timedelta
from dateutil import parser as date_parser

import gspread
from second_brain.config import Settings
from second_brain.models import SourceStatus
from second_brain.utils import safe_float

def fetch_google_expenses(settings: Settings, target_date: date) -> tuple[dict, SourceStatus]:
    """
    Fetches expenses from Google Sheets, calculating daily totals for target_date 
    and cumulative totals for the corresponding week.
    """
    
    # 1. Guard Clauses: Check configuration
    if not settings.google_sheets_enabled:
        return {}, SourceStatus("google_sheets", True, "disabled by config", 0)

    if not settings.google_spreadsheet_id or not settings.google_service_account_file.exists():
        return {}, SourceStatus("google_sheets", False, "missing spreadsheet id or service account file", 0)

    # 2. Connection: Connect to the Sheet
    try:
        client = gspread.service_account(filename=str(settings.google_service_account_file))
        spreadsheet = client.open_by_key(settings.google_spreadsheet_id)
        worksheet = spreadsheet.worksheet(settings.google_worksheet_name)
        rows = worksheet.get_all_records()
    except Exception as exc:
        return {}, SourceStatus("google_sheets", False, f"query failed: {exc}", 0)

    # 3. Initialization
    daily_by_category = defaultdict(float)
    weekly_by_category = defaultdict(float)
    total_daily_spent = 0.0
    total_weekly_spent = 0.0
    daily_records_count = 0

    # Date Logic: Define the boundaries of the week (Monday to Sunday)
    week_start = target_date - timedelta(days=target_date.weekday())
    week_end = week_start + timedelta(days=6)

    # 4. Processing: Loop through every row in the spreadsheet
    for row in rows:
        # Flexible key matching (handles different column naming conventions)
        # val helps find the column regardless of capitalization
        get_val = lambda *keys: next((row.get(k) for k in keys if row.get(k)), None)

        raw_date = get_val("Date", "date", "Spent On")
        raw_amount = get_val("Amount", "amount")
        # .strip().title() ensures "food ", "FOOD", and "Food" are treated as "Food"
        category = str(get_val("Category", "category") or "Other").strip().title()

        if not raw_date or raw_amount is None:
            continue

        try:
            row_date = date_parser.parse(str(raw_date)).date()
            amount = safe_float(raw_amount)
        except (ValueError, TypeError):
            continue

        # Logic: If row is within the current week
        if week_start <= row_date <= week_end:
            total_weekly_spent += amount
            weekly_by_category[category] += amount

        # Logic: If row is exactly the target day
        if row_date == target_date:
            total_daily_spent += amount
            daily_by_category[category] += amount
            daily_records_count += 1

    # 5. Budget Calculation
    remaining_weekly_budget = (
        max(0.0, settings.weekly_budget - total_weekly_spent) 
        if settings.weekly_budget > 0 else 0.0
    )

    # 6. Final Payload
    payload = {
        "total_spent": round(total_daily_spent, 2),
        "weekly_spent": round(total_weekly_spent, 2),
        "remaining_weekly_budget": round(remaining_weekly_budget, 2),
        "by_category": dict(daily_by_category),
        "weekly_by_category": dict(weekly_by_category),
    }

    status_msg = f"Synced {daily_records_count} expenses for {target_date}"
    return payload, SourceStatus("google_sheets", True, status_msg, daily_records_count)