# import json, glob
# for label in ['load-test-seattle', 'load-test-nashville', 'load-test-boston']:
#     files = sorted(glob.glob(f'output/raw_permits_{label}_*.json'))
#     latest = files[-1]
#     print(f'--- {label} ---')
#     data = json.load(open(latest))
#     for r in data:
#         print('-', r.get('workDescription', '')[:150])
#     print()



# import json, glob
# for label in ['load-test-seattle', 'load-test-nashville', 'load-test-boston']:
#     files = sorted(glob.glob(f'output/raw_permits_{label}_*.json'))
#     latest = files[-1]
#     data = json.load(open(latest))
#     print(f'=== {label}: full record for permit #1 ===')
#     print(json.dumps(data[0], indent=2))
#     print()

import sys; sys.path.insert(0, 'src')
import json, glob
from extract import classify_permits
files = sorted(glob.glob('output/raw_permits_load-test-seattle_*.json'))
records = json.load(open(files[-1]))
leads = classify_permits(records)
for l in leads:
    print(l['interest_tier'], '-', l['address'], '-', l['reasoning'][:80])
