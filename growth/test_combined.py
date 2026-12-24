"""Include the joint checks in standard CI now that production is on main."""
from growth import check_listings


def load_tests(loader, tests, pattern):
    return loader.loadTestsFromTestCase(check_listings.Combined)
