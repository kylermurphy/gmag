"""CARISMA loader: F01 files (fixed width, 1 s, X Y Z and a flag that is '.' for good data)."""
import gzip
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from gmag import utils
from gmag.arrays import carisma


def f01(site, day, rows):
    """An F01.gz file; rows are (x, y, z, flag), one per second from 00:00."""
    t = pd.date_range(day, periods=len(rows), freq='s')
    lines = [f'{site} 56.376 265.360 {day} XYZ synthetic test data']
    lines += [f'{ti:%Y%m%d%H%M%S}{x:10.3f}{y:10.3f}{z:10.3f} {flag}'
              for ti, (x, y, z, flag) in zip(t, rows)]
    return gzip.compress(('\n'.join(lines) + '\n').encode())


def url(site, day):
    d = pd.Timestamp(day)
    return f'/FGM/1Hz/{d:%Y/%m/%d}/{d:%Y%m%d}{site}.F01.gz'


GOOD = [(9000.0 + i, -500.0, 58000.0, '.') for i in range(5)]


def test_list_files(web):
    f = carisma.list_files('gill', '2011-12-31', edate='2012-01-01')
    assert list(f['fname']) == ['20111231GILL.F01.gz', '20120101GILL.F01.gz']
    assert f['hdir'][1] == web.url + 'FGM/1Hz/2012/01/01/'
    assert Path(f['dir'][1]) == Path(carisma.local_dir, '2012', '01', '01')
    assert list(carisma.list_files('GILL', '2012-01-01', gz=False)['fname']) == ['20120101GILL.F01']


def test_load_downloads_and_rotates(web):
    web.files[url('GILL', '2012-01-01')] = f01('GILL', '2012-01-01', GOOD)
    df, meta = carisma.load('GILL', '2012-01-01')

    assert list(df.columns) == ['GILL_X', 'GILL_Y', 'GILL_Z', 'GILL_H', 'GILL_D']
    assert df.index[0] == pd.Timestamp('2012-01-01') and len(df) == 5
    np.testing.assert_allclose(df['GILL_X'], [9000, 9001, 9002, 9003, 9004])

    dec = np.deg2rad(utils.load_station_coor('GILL', 2012)['declination'][0])
    np.testing.assert_allclose(df['GILL_H'], df['GILL_X'] * np.cos(dec) + df['GILL_Y'] * np.sin(dec))
    np.testing.assert_allclose(df['GILL_D'], df['GILL_Y'] * np.cos(dec) - df['GILL_X'] * np.sin(dec))

    assert meta['code'][0] == 'GILL' and meta['array'][0] == 'CARISMA'
    assert meta['Time Resolution'][0] == 1.0
    assert meta['PI'][0] == 'Ian Mann'


def test_load_several_sites_and_days(web):
    for site in ('GILL', 'ISLL'):
        for day in ('2012-01-01', '2012-01-02'):
            web.files[url(site, day)] = f01(site, day, GOOD)
    df, meta = carisma.load(['GILL', 'isll'], '2012-01-01', ndays=2)
    assert len(df) == 10
    assert {'GILL_H', 'ISLL_H'} <= set(df.columns)
    assert list(meta['code']) == ['GILL', 'ISLL']


def test_bad_data_become_nan(web):
    rows = GOOD[:3] + [(9000.0, -500.0, 58000.0, 'x'), (9000.0, -500.0, -1.0, '.')]
    web.files[url('GILL', '2012-01-01')] = f01('GILL', '2012-01-01', rows)
    df, _ = carisma.load('GILL', '2012-01-01', drop_flag=False)
    assert list(df['GILL_X'].isna()) == [False, False, False, True, True]
    assert list(df['GILL_H'].isna()) == [False, False, False, True, True]
    assert list(df['GILL_flag']) == ['.', '.', '.', 'x', '.']


def test_existing_file_is_not_downloaded_again_unless_forced(web):
    path = url('GILL', '2012-01-01')
    web.files[path] = f01('GILL', '2012-01-01', GOOD)
    carisma.load('GILL', '2012-01-01')
    carisma.load('GILL', '2012-01-01')
    assert web.requests == [path]

    web.files[path] = f01('GILL', '2012-01-01', GOOD[:3])
    df, _ = carisma.load('GILL', '2012-01-01', force=True)
    assert web.requests == [path, path]
    assert len(df) == 3


def test_file_not_on_server(web, capsys):
    assert carisma.load('GILL', '2012-01-01') is None
    assert 'Error in request: 404' in capsys.readouterr().out


def test_no_download(web):
    assert carisma.load('GILL', '2012-01-01', dl=False) is None
    assert web.requests == []


@pytest.mark.parametrize('year', [2012, 2100])
def test_metadata_without_a_station_file(web, year):
    """A year with no yearly station file: no H and D, geographic metadata only."""
    day = f'{year}-01-01'
    web.files[url('GILL', day)] = f01('GILL', day, GOOD)
    df, meta = carisma.load('GILL', day)
    assert ('GILL_H' in df.columns) == (year == 2012)
    assert meta['name'][0] == 'Gillam'
