"""Historical checks. Times UTC, rounded down to an even minute before the report."""
from radar import datetime, timedelta, UTC, run, archive
import json
import sys

CASES = [
    ('201708022104', 'brawley-dip', 718272),
    ('201708130944', 'pr-sandario-emigh', 718399),
    ('202108120700', 'pr-kinney-javelina', 981231),
    ('202108170710', 'brawley-dip', 982491),
    ('202208191942', 'pr-sandario-ina', 1053904),
]

if __name__ == '__main__':
    for delta in [0, -7, 7]:
        for stamp, point, event in CASES:
            target = datetime.strptime(stamp, '%Y%m%d%H%M').replace(tzinfo=UTC) + timedelta(days=delta)
            for delay in ([0, 10] if delta == 0 else [0]):
                try:
                    result = run(target-timedelta(minutes=delay), archive)
                    bins = result['points'].get(point)
                    print(json.dumps(dict(event=event, days=delta, delay=delay, point=point,
                                          scan=result['scan'], inches=sum(bins[delay//5:delay//5+12]) if bins else None)), flush=True)
                except Exception as error:
                    print(event, delta, delay, error, file=sys.stderr)
                    raise
