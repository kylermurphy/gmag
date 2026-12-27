"""utils.download_file: what is saved, and what a failed download leaves behind."""
import gzip

import pytest
import requests

from gmag import utils


def test_download_file(web, tmp_path):
    web.files['/a.cdf'] = data = bytes(range(256)) * 1000
    fn = str(tmp_path / 'a.cdf')
    assert utils.download_file(web.url + 'a.cdf', fn) == fn
    assert (tmp_path / 'a.cdf').read_bytes() == data
    assert [p.name for p in tmp_path.iterdir()] == ['a.cdf']


def test_gz_file_is_saved_as_served(web, tmp_path):
    """Some servers mark .gz files as gzip-encoded; they must not be unpacked."""
    web.files['/a.gz'] = data = gzip.compress(b'data')
    web.headers['/a.gz'] = {'Content-Encoding': 'gzip'}
    utils.download_file(web.url + 'a.gz', str(tmp_path / 'a.gz'))
    assert (tmp_path / 'a.gz').read_bytes() == data


@pytest.mark.parametrize('case', ['404', 'incomplete', 'offline'])
def test_failed_download_keeps_the_old_file(web, tmp_path, case):
    url = web.url + 'a.cdf'
    if case == 'incomplete':
        web.files['/a.cdf'] = b'short'
        web.headers['/a.cdf'] = {'Content-Length': '100'}
    elif case == 'offline':
        url = 'http://127.0.0.1:9/a.cdf'
    (tmp_path / 'a.cdf').write_bytes(b'old')
    with pytest.raises(requests.exceptions.RequestException):
        utils.download_file(url, str(tmp_path / 'a.cdf'))
    assert (tmp_path / 'a.cdf').read_bytes() == b'old'
    assert [p.name for p in tmp_path.iterdir()] == ['a.cdf']
