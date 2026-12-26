"""THEMIS loader: one CDF file per station and day, already in geomagnetic coordinates."""
from pathlib import Path

import numpy as np
import pandas as pd
from cdflib.cdfwrite import CDF

from gmag.arrays import themis

LABELS = ['Magnetic North - H', 'Magnetic East - D', 'Vertical Down - Z']


def cdf(path, site, day, hdz):
    """The bytes of a CDF holding the variables and attributes that themis.load reads."""
    s = site.lower()
    t = (pd.date_range(day, periods=len(hdz), freq='500ms') - pd.Timestamp(0)).total_seconds()

    def spec(name, dtype, elements=1, dims=()):
        return {'Variable': name, 'Data_Type': dtype, 'Num_Elements': elements,
                'Rec_Vary': True, 'Dim_Sizes': list(dims)}

    with CDF(path, delete=True) as f:
        f.write_globalattrs({'PI_name': {0: 'V. Angelopoulos'},
                             'PI_affiliation': {0: 'UCLA'},
                             'Time_resolution': {0: '0.5s'}})
        f.write_var(spec(f'thg_mag_{s}', f.CDF_FLOAT, dims=[3]),
                    var_data=np.asarray(hdz, dtype='float32'))
        f.write_var(spec(f'thg_mag_{s}_time', f.CDF_DOUBLE), var_data=np.asarray(t))
        f.write_var(spec(f'thg_mag_{s}_labl', f.CDF_CHAR, elements=18, dims=[1]),
                    var_data=np.array([[lab] for lab in LABELS]))
    return Path(path).read_bytes()


def url(site, day):
    d = pd.Timestamp(day)
    s = site.lower()
    return f'/thg/l2/mag/{s}/{d:%Y}/thg_l2_mag_{s}_{d:%Y%m%d}_v01.cdf'


HDZ = [(11000.0 + i, -50.0, 56000.0) for i in range(4)]


def test_list_files(web):
    f = themis.list_files('KUUJ', '2012-01-01', ndays=2)
    assert list(f['fname']) == ['thg_l2_mag_kuuj_20120101_v01.cdf', 'thg_l2_mag_kuuj_20120102_v01.cdf']
    assert f['hdir'][0] == web.url + 'thg/l2/mag/kuuj/2012/'
    assert Path(f['dir'][0]) == Path(themis.local_dir, 'kuuj', '2012')


def test_load_downloads(web, tmp_path):
    web.files[url('KUUJ', '2012-01-01')] = cdf(tmp_path / 'a.cdf', 'KUUJ', '2012-01-01', HDZ)
    df, meta = themis.load('KUUJ', '2012-01-01')

    assert list(df.columns) == ['KUUJ_H', 'KUUJ_D', 'KUUJ_Z']
    assert list(df.index) == list(pd.date_range('2012-01-01', periods=4, freq='500ms'))
    np.testing.assert_allclose(df.to_numpy(), HDZ)

    assert meta['code'][0] == 'KUUJ'
    assert meta['Time Resolution'][0] == 0.5
    # where the data come from has to reach the user
    assert 'V. Angelopoulos' in meta['PI'][0]
    assert 'UCLA' in meta['Institution'][0]
    assert meta['Coordinates'][0] == ', '.join(LABELS)


def test_load_several_sites_and_days(web, tmp_path):
    for site in ('KUUJ', 'FYKN'):
        for day in ('2012-01-01', '2012-01-02'):
            web.files[url(site, day)] = cdf(tmp_path / 'a.cdf', site, day, HDZ)
    df, meta = themis.load(['KUUJ', 'FYKN'], '2012-01-01', edate='2012-01-02')
    assert len(df) == 8
    assert {'KUUJ_H', 'FYKN_H'} <= set(df.columns)
    assert list(meta['code']) == ['KUUJ', 'FYKN']


def test_existing_file_is_not_downloaded_again_unless_forced(web, tmp_path):
    path = url('KUUJ', '2012-01-01')
    web.files[path] = cdf(tmp_path / 'a.cdf', 'KUUJ', '2012-01-01', HDZ)
    themis.load('KUUJ', '2012-01-01')
    themis.load('KUUJ', '2012-01-01')
    assert web.requests == [path]

    web.files[path] = cdf(tmp_path / 'a.cdf', 'KUUJ', '2012-01-01', HDZ[:2])
    df, _ = themis.load('KUUJ', '2012-01-01', force=True)
    assert web.requests == [path, path]
    assert len(df) == 2


def test_file_not_on_server(web, capsys):
    df, meta = themis.load('KUUJ', '2012-01-01')
    assert df.empty and meta.empty
    assert 'HTTP file not found thg_l2_mag_kuuj_20120101_v01.cdf' in capsys.readouterr().out
    assert not list(Path(themis.local_dir).rglob('*.cdf'))
