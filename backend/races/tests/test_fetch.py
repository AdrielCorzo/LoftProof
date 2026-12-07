from unittest import mock

from django.core.cache import cache
from django.test import SimpleTestCase, override_settings

from races import fetch

BASE = "https://derby.example.com"


class Clock:
    """Reloj de mentira: dormir adelanta la hora, así las pruebas no esperan de verdad."""

    def __init__(self):
        self.now, self.sleeps = 1000.0, []

    def time(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(round(seconds, 2))
        self.now += seconds


@override_settings(SCRAPER_DELAY_SECONDS=3, SCRAPER_MAX_DELAY_SECONDS=60, SCRAPER_ROBOTS_CACHE_MINUTES=60)
class PoliteFetchTests(SimpleTestCase):
    def setUp(self):
        cache.clear()
        self.clock = Clock()
        self.downloads, self.jars = [], []
        self.robots = "User-agent: *\nDisallow: /admin/\n"
        for target, replacement in (("time.time", self.clock.time), ("time.sleep", self.clock.sleep)):
            patcher = mock.patch(f"races.fetch.{target}", replacement)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = mock.patch("races.fetch._download", self.download)
        patcher.start()
        self.addCleanup(patcher.stop)

    def download(self, url, base_url, limit_bytes, jar=None):
        self.downloads.append(url)
        self.jars.append(jar)
        if url.endswith("/robots.txt"):
            if self.robots is None:
                raise fetch.FetchError("La web respondió 404.")
            return self.robots
        return "<html>resultados</html>"

    def test_pause_between_visits_to_the_same_site(self):
        fetch.fetch(f"{BASE}/final.html", BASE)
        fetch.fetch(f"{BASE}/hotspot.html", BASE)
        # robots.txt se pide una sola vez y entre cada visita pasan 3 segundos.
        self.assertEqual(self.downloads, [f"{BASE}/robots.txt", f"{BASE}/final.html", f"{BASE}/hotspot.html"])
        self.assertEqual(self.clock.sleeps, [3, 3])

    def test_no_pause_when_enough_time_has_passed(self):
        fetch.fetch(f"{BASE}/final.html", BASE)
        self.clock.now += 300
        self.clock.sleeps.clear()
        fetch.fetch(f"{BASE}/hotspot.html", BASE)
        self.assertEqual(self.clock.sleeps, [])

    def test_other_sites_do_not_wait_for_each_other(self):
        fetch.fetch(f"{BASE}/final.html", BASE)
        self.clock.sleeps.clear()
        fetch._get("https://otra.example.org/r.html", "https://otra.example.org", 1024)
        self.assertEqual(self.clock.sleeps, [])

    def test_crawl_delay_is_respected(self):
        self.robots = "User-agent: *\nCrawl-Delay: 20\n"
        fetch.fetch(f"{BASE}/final.html", BASE)
        fetch.fetch(f"{BASE}/hotspot.html", BASE)
        self.assertEqual(self.clock.sleeps, [20, 20])

    def test_request_rate_is_respected(self):
        self.robots = "User-agent: *\nRequest-rate: 1/10\n"
        fetch.fetch(f"{BASE}/final.html", BASE)
        self.assertEqual(self.clock.sleeps, [10])

    def test_crawl_delay_longer_than_our_maximum_blocks(self):
        self.robots = "User-agent: *\nCrawl-delay: 600\n"
        with self.assertRaisesMessage(fetch.Blocked, "600 s"):
            fetch.fetch(f"{BASE}/final.html", BASE)
        self.assertEqual(self.downloads, [f"{BASE}/robots.txt"])

    def test_robots_rule_for_our_bot_wins(self):
        self.robots = "User-agent: LoftProofBot\nDisallow: /\n\nUser-agent: *\nDisallow:\n"
        with self.assertRaisesMessage(fetch.Blocked, "robots.txt"):
            fetch.fetch(f"{BASE}/final.html", BASE)

    def test_badly_written_address_is_refused(self):
        with self.assertRaises(fetch.Blocked):
            fetch.fetch("http://[mal", BASE)
        self.assertEqual(self.downloads, [])

    def test_site_without_robots_txt_is_readable(self):
        self.robots = None
        self.assertEqual(fetch.fetch(f"{BASE}/final.html", BASE), "<html>resultados</html>")

    def test_checking_robots_by_hand_always_asks_the_site(self):
        self.assertTrue(fetch.robots_allows(f"{BASE}/final.html", BASE))
        self.robots = "User-agent: *\nDisallow: /\n"
        self.assertFalse(fetch.robots_allows(f"{BASE}/final.html", BASE))
        # …y lo que acaba de leer vale para la siguiente página.
        with self.assertRaises(fetch.Blocked):
            fetch.fetch(f"{BASE}/final.html", BASE)
        self.assertEqual(self.downloads.count(f"{BASE}/robots.txt"), 2)

    def test_robots_copy_expires(self):
        fetch.fetch(f"{BASE}/final.html", BASE)
        cache.delete("scraper:robots:derby.example.com")
        fetch.fetch(f"{BASE}/hotspot.html", BASE)
        self.assertEqual(self.downloads.count(f"{BASE}/robots.txt"), 2)

    def test_session_cookies_go_with_the_pages_but_not_with_robots(self):
        jar = fetch.new_session()
        fetch.fetch(f"{BASE}/final.html", BASE, jar=jar)
        fetch.fetch(f"{BASE}/hotspot.html", BASE)
        self.assertEqual(self.jars, [None, jar, None])

    @override_settings(SCRAPER_DELAY_SECONDS=0)
    def test_pause_can_be_turned_off(self):
        fetch.fetch(f"{BASE}/final.html", BASE)
        fetch.fetch(f"{BASE}/hotspot.html", BASE)
        self.assertEqual(self.clock.sleeps, [])
