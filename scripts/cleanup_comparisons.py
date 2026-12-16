"""Bounded expired comparison-container cleanup; dry-run unless --apply."""
import argparse
from Backend.repositories.saved_trips import get_saved_repository
from Backend.repositories.recommendations import cleanup_sets

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--apply',action='store_true');args=p.parse_args()
    print({'mode':'apply' if args.apply else 'dry_run','expired_comparison_containers':cleanup_sets(get_saved_repository(),apply=args.apply)})
