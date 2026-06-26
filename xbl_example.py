from os import getenv

from dotenv import load_dotenv

from xbl_api import XblApiError, XblClient


def main() -> None:
    load_dotenv()

    api_key = getenv("XBL_API_KEY")
    if not api_key:
        raise SystemExit("Set XBL_API_KEY in your .env or environment before running this script.")

    client = XblClient(api_key=api_key, language="en-US")

    try:
        me = client.account_me()
    except XblApiError as exc:
        print(f"OpenXBL /v2/account failed: {exc}")
        print(f"Status: {exc.status_code}")
        if exc.payload is not None:
            print(f"Payload: {exc.payload}")
        if exc.rate_limit:
            print(f"Rate limit remaining: {exc.rate_limit.remaining}")
        raise SystemExit(1) from exc

    try:
        achievements = client.achievements_v2()
    except XblApiError as exc:
        print(f"OpenXBL /v2/achievements failed: {exc}")
        print(f"Status: {exc.status_code}")
        if exc.payload is not None:
            print(f"Payload: {exc.payload}")
        if exc.rate_limit:
            print(f"Rate limit remaining: {exc.rate_limit.remaining}")
        raise SystemExit(1) from exc

    print("Account:", me)
    print("Achievements:", achievements)
    if client.last_rate_limit:
        print("Rate limit info:", client.last_rate_limit)


if __name__ == "__main__":
    main()
