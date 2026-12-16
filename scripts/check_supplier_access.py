"""Offline setup status by default; an explicit --probe-hotel performs one read-only call."""
import argparse
import json
import sys
from pydantic import ValidationError
from Backend.suppliers.booking import AvailabilityProbe, SupplierAccessError, readiness, probe_availability


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--probe-hotel', metavar='LISTING_ID')
    parser.add_argument('--checkin')
    parser.add_argument('--checkout')
    parser.add_argument('--adults-per-room', type=int, nargs='+')
    parser.add_argument('--booker-country')
    parser.add_argument('--platform', choices=['desktop','mobile','android','ios','tablet'])
    args = parser.parse_args()
    if not args.probe_hotel:
        print(json.dumps(readiness(), indent=2))
        return 0
    try:
        probe = AvailabilityProbe.model_validate({'listing_id': args.probe_hotel, 'checkin': args.checkin,
            'checkout': args.checkout, 'adults_per_room': args.adults_per_room,
            'booker_country': args.booker_country, 'platform': args.platform})
        print(json.dumps(probe_availability(probe), indent=2))
        return 0
    except ValidationError:
        print(json.dumps({'status':'invalid_request','message':'Provide exact future dates, adult allocation per room, country and platform.'}))
    except SupplierAccessError as error:
        print(json.dumps({'status':str(error),'total_minor':None}))
    return 1


if __name__ == '__main__':
    sys.exit(main())
