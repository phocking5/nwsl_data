"""Print the NWSL iterations (seasons) this account can access."""

import os

import pandas as pd
from dotenv import load_dotenv

from nwsl_data.client import ImpectClient

NWSL_COMPETITION_ID = 225  # "National Women’s Soccer League" (curly apostrophe)


def main() -> None:
    load_dotenv()
    client = ImpectClient(
        username=os.environ["IMPECT_USERNAME"],
        password=os.environ["IMPECT_PASSWORD"],
    )

    iterations = [
        it
        for it in client.iterations()
        if it["competition"]["id"] == NWSL_COMPETITION_ID
    ]
    print(f"Found {len(iterations)} NWSL iterations:")

    df = pd.DataFrame(iterations)
    print(df[["id", "season", "dataVersion"]].to_string(index=False))


if __name__ == "__main__":
    main()
