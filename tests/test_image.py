"""IMAGE loader: col2 text files (10 s, one file a day holding every station)."""
import gzip
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from gmag import utils
from gmag.arrays import image


def col2(day, data):
    """A gzipped col2 file; data maps station -> list of (x, y, z), one per 10 s."""
    n = len(next(iter(data.values())))
    head = 'YYYY MM DD HH MM SS' + ''.join(
        f'{s + " " + c:>10}' for s in data for c in 'XYZ')
    lines = [head, '-' * len(head)]
    for i, t in enumerate(pd.date_range(day, periods=n, freq='10s')):
        lines.append(f'{t:%Y %m %d %H %M %S}'
                     + ''.join(f'{v:10.1f}' for s in data for v in data[s][i]))
    return gzip.compress(('\n'.join(lines) + '\n').encode())


def url(day):
    return (f'/image?starttime={pd.Timestamp(day):%Y%m%d}'
            '&length=1440&format=text&sample_rate=10&compress')


AND = [(11000.0 + i, 900.0, 51000.0) for i in range(4)]
BJN = [(9000.0 + i, 600.0, 53000.0) for i in range(4)]


def test_list_files(web):
    f = image.list_files('2012-01-01', ndays=2)
    assert list(f['fname']) == ['image2012010100.col2.gz', 'image2012010200.col2.gz']
    assert Path(f['dir'][0]) == Path(image.local_dir, '2012', '01')


def test_load_downloads_and_rotates(web):
    web.files[url('2012-01-01')] = col2('2012-01-01', {'AND': AND, 'BJN': BJN})
    df, meta = image.load('AND', '2012-01-01')

    assert list(df.columns) == ['AND_X', 'AND_Y', 'AND_Z', 'AND_H', 'AND_D']
    assert list(df.index) == list(pd.date_range('2012-01-01', periods=4, freq='10s'))
    np.testing.assert_allclose(df['AND_X'], [11000, 11001, 11002, 11003])

    dec = np.deg2rad(utils.load_station_coor('AND', 2012)['declination'][0])
    np.testing.assert_allclose(df['AND_H'], df['AND_X'] * np.cos(dec) + df['AND_Y'] * np.sin(dec))
    np.testing.assert_allclose(df['AND_D'], df['AND_Y'] * np.cos(dec) - df['AND_X'] * np.sin(dec))

    assert meta['code'][0] == 'AND' and meta['array'][0] == 'IMAGE'
    assert meta['Time Resolution'][0] == 10.0


def test_load_several_sites_and_days(web):
    for day in ('2012-01-01', '2012-01-02'):
        web.files[url(day)] = col2(day, {'AND': AND, 'BJN': BJN})
    df, meta = image.load(['AND', 'BJN'], '2012-01-01', edate='2012-01-02')
    assert len(df) == 8 and df.index.is_monotonic_increasing
    assert {'AND_H', 'BJN_H'} <= set(df.columns)
    assert list(meta['code']) == ['AND', 'BJN']


def test_missing_values_become_nan(web):
    rows = AND[:3] + [(99999.9, 99999.9, 99999.9)]
    web.files[url('2012-01-01')] = col2('2012-01-01', {'AND': rows})
    df, _ = image.load('AND', '2012-01-01')
    assert list(df['AND_X'].isna()) == [False, False, False, True]
    assert list(df['AND_H'].isna()) == [False, False, False, True]


def test_variations_are_not_rotated(web):
    """Stations with negative Z measure variations, so H and D can't be derived."""
    web.files[url('2012-01-01')] = col2('2012-01-01', {'AND': [(1.0, 2.0, -3.0)] * 3})
    df, _ = image.load('AND', '2012-01-01')
    assert df['AND_H'].isna().all() and df['AND_D'].isna().all()
    assert (df['AND_Z'] == -3).all()


def test_existing_file_is_not_downloaded_again_unless_forced(web):
    web.files[url('2012-01-01')] = col2('2012-01-01', {'AND': AND})
    image.load('AND', '2012-01-01')
    image.load('AND', '2012-01-01')
    assert web.requests == [url('2012-01-01')]

    web.files[url('2012-01-01')] = col2('2012-01-01', {'AND': AND[:2]})
    df, _ = image.load('AND', '2012-01-01', force=True)
    assert len(web.requests) == 2 and len(df) == 2


def test_file_not_on_server_raises(web):
    with pytest.raises(OSError, match='404'):
        image.load('AND', '2012-01-01')
    assert not list(Path(image.local_dir).rglob('*.gz'))


def test_unknown_station(web, capsys):
    web.files[url('2012-01-01')] = col2('2012-01-01', {'AND': AND})
    assert image.load('XXX', '2012-01-01') == (None, None)
    assert 'Station not found: XXX' in capsys.readouterr().out
