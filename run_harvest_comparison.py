"""Run shared whole-cohort harvest policy; preserve diagnostic outputs."""
from run_strategy_comparison import main, MAX_EXTENSION_WEEKS

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Regenerate one operational comparison cycle.")
    parser.add_argument("--site", default="naveide", help="Site key in config/sites.json (default: naveide)")
    parser.add_argument("--cycle", type=int, default=5, help="Complete historical cycle ID (default: 5)")
    parser.add_argument("--table-boundaries", choices=['error','clamp'], default='clamp',
                        help="Explicit rule for lookups outside table support")
    parser.add_argument("--max-extension-weeks", type=int, default=MAX_EXTENSION_WEEKS,
                        help="Weeks allowed beyond observed fallowing to reach harvest (0 = stop at fallowing)")
    args = parser.parse_args()
    main(site=args.site, operational=True, cycle_id=args.cycle,
         table_boundary_policy=args.table_boundaries, max_extension_weeks=args.max_extension_weeks)
