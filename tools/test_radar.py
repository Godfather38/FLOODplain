import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from radar import UTC, datetime, forecast, latest, live, np, shift


class RadarTest(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2021, 8, 17, 7, 10, tzinfo=UTC)
        self.point = [{'id': 'test', 'lat': 32.245, 'lon': -111.245}]
        self.storm = np.zeros((350, 350))
        self.storm[170:181, 160:171] = 25.4

    def test_direction_and_timing(self):
        frames = [np.roll(self.storm, dx, axis=1) for dx in (-4, -2, 0)]
        np.testing.assert_equal(shift(*frames[:2]), [0, 2])
        bins = forecast(frames, self.point, self.now)['points']['test']
        self.assertEqual(len(bins), 15)
        self.assertEqual(bins[0], 0)
        self.assertGreater(bins[6], 0.08)

    def test_no_motion_and_units(self):
        self.storm.fill(0)
        self.storm[162:184, 162:184] = 25.4
        bins = forecast([self.storm]*3, self.point, self.now)['points']['test']
        self.assertAlmostEqual(sum(bins[:12]), 1, places=5)

    def test_missing_or_inconsistent_motion(self):
        self.assertEqual(forecast([self.storm*0]*3, self.point, self.now)['status'], 'no-track')
        self.assertIsNone(shift(self.storm, self.storm*np.nan))
        frames = [self.storm, np.roll(self.storm, 6, axis=1), self.storm]
        self.assertEqual(forecast(frames, self.point, self.now)['status'], 'no-track')

    def test_scan_selection(self):
        files = b' '.join(b'MRMS_PrecipRate_00.00_20210817-'+s+b'00.grib2.gz'
                          for s in [b'0654', b'0702', b'0710', b'0718'])
        with patch('radar.download', return_value=files):
            self.assertEqual(latest(self.now), self.now)
            with self.assertRaises(ValueError):
                latest(self.now.replace(hour=8))


    def test_missing_ncep_file_reads_s3_copy(self):
        def fake(url):
            if 'mrms.ncep' in url:
                raise HTTPError(url, 404, 'Not Found', None, None)
            return url.encode()
        with patch('radar.download', side_effect=fake):
            self.assertIn(b'noaa-mrms-pds.s3.amazonaws.com/CONUS/PrecipRate_00.00/20210817/'
                          b'MRMS_PrecipRate_00.00_20210817-071000', live(self.now))


if __name__ == '__main__':
    unittest.main()
