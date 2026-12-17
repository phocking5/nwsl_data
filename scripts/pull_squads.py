"""Download the squads list for each NWSL iteration.

Saves each response as JSON to data/raw/iterations/{iteration_id}/squads.json.
Files that already exist are skipped unless --force is passed.
"""

import argparse
import json
import os
from pathlib import Path

from dotenv import load_dotenv

from nwsl_data.client import ImpectClient

NWSL_COMPETITION_ID = 225  # "National Women’s Soccer League" (curly apostrophe)
RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--force",
        action="store_true",
        help="re-download files that already exist",
    )
    args = parser.parse_args()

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
    print(f"Found {len(iterations)} NWSL iterations")

    total_squads = 0

    for iteration in iterations:
        iteration_id = iteration["id"]
        out_file = RAW_DIR / "iterations" / str(iteration_id) / "squads.json"

        if out_file.exists() and not args.force:
            print(f"Skipping iteration {iteration_id}: {out_file} already exists")
            squads = json.loads(out_file.read_text())
        else:
            squads = client.squads(iteration_id)
            out_file.parent.mkdir(parents=True, exist_ok=True)
            out_file.write_text(json.dumps(squads, indent=2))
            print(f"Saved iteration {iteration_id} to {out_file}")

        total_squads += len(squads)
        print(f"  {iteration['season']}: {len(squads)} squads")

    print(f"Total squads: {total_squads}")


if __name__ == "__main__":
    main()
