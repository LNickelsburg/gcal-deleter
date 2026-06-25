import os
import json
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = ["https://www.googleapis.com/auth/calendar"]

def get_service():
    creds = None
    if os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
            creds = flow.run_local_server(port=0)
        with open("token.json", "w") as f:
            f.write(creds.to_json())
    return build("calendar", "v3", credentials=creds)


def get_hidden_calendars(service):
    hidden = []
    page_token = None
    while True:
        result = service.calendarList().list(
            showHidden=True,
            maxResults=250,
            pageToken=page_token,
        ).execute()

        for cal in result.get("items", []):
            if cal.get("hidden", False):
                hidden.append({
                    "id": cal["id"],
                    "summary": cal.get("summary", "(no name)"),
                    "primary": cal.get("primary", False),
                    "accessRole": cal.get("accessRole", ""),
                })

        page_token = result.get("nextPageToken")
        if not page_token:
            break

    return hidden


def delete_hidden_calendars(service, dry_run=True, hard_delete_owned=False):
    hidden = get_hidden_calendars(service)

    if not hidden:
        print("No hidden calendars found.")
        return

    print(f"\nFound {len(hidden)} hidden calendar(s):\n")
    for cal in hidden:
        role = cal["accessRole"]
        owned = role == "owner" and not cal["primary"]
        action = "HARD DELETE (owned)" if (hard_delete_owned and owned) else "remove from list"
        print(f"  [{action}] {cal['summary']} (id: {cal['id']}, role: {role})")

    if dry_run:
        print("\n-- DRY RUN: no changes made. Set dry_run=False to execute. --")
        return

    confirm = input(f"\nProceed with deleting {len(hidden)} calendar(s)? [yes/no]: ").strip().lower()
    if confirm != "yes":
        print("Aborted.")
        return

    for cal in hidden:
        cal_id = cal["id"]
        summary = cal["summary"]
        owned = cal["accessRole"] == "owner" and not cal["primary"]

        try:
            if hard_delete_owned and owned:
                # Permanently deletes a calendar you own
                service.calendars().delete(calendarId=cal_id).execute()
                print(f"  Hard-deleted: {summary}")
            else:
                # Removes from your calendar list (unsubscribe)
                service.calendarList().delete(calendarId=cal_id).execute()
                print(f"  Removed from list: {summary}")
        except Exception as e:
            print(f"  ERROR on {summary}: {e}")

    print("\nDone.")


if __name__ == "__main__":
    service = get_service()
    delete_hidden_calendars(
        service,
        dry_run=False,           # flip to False to actually delete
        hard_delete_owned=True  # flip to True to permanently delete calendars you own
    )