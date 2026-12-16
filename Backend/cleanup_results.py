"""Dry-run by default. Delete only expired unsaved, unreferenced results."""
import argparse
from Backend.repositories.saved_trips import get_saved_repository

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    try:
        repository=get_saved_repository()
        count=repository.cleanup_expired(apply=args.apply)
        print(f'{"Removed" if args.apply else "Eligible expired results"}: {count}')
        keys=repository.cleanup_retry_keys(apply=args.apply)
        print(f'{"Removed retry keys" if args.apply else "Eligible expired retry keys"}: {keys}')
    except Exception:
        parser.exit(1,'Cleanup could not verify storage. No unverified deletion was attempted.\n')
