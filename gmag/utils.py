# -*- coding: utf-8 -*-
"""
Simple set of utilites for reading in array locations

"""

import pandas as pd
import numpy as np
import os
import requests
import urllib3


def download_file(url, fn, timeout=60):
    """Download a file, streaming it to disk.

    The data are written to a temporary file next to ``fn``, which replaces ``fn`` only once
    the download is complete, so an interrupted download never leaves a partial data file.

    Parameters
    ----------
    url : str
        Address of the file
    fn : str
        Local file name to save to
    timeout : float, optional
        Seconds to wait for the server to connect or to send more data, by default 60

    Returns
    -------
    fn : str
        Local file name

    Raises
    ------
    requests.exceptions.RequestException
        If the file can't be downloaded, including HTTP errors such as 404
    """
    part = fn + '.part'
    try:
        # Save the bytes exactly as they are stored on the server: by default requests
        # unpacks responses marked as gzip, which would corrupt the .gz data files.
        with requests.get(url, stream=True, timeout=timeout,
                          headers={'Accept-Encoding': 'identity'}) as req:
            req.raise_for_status()
            with open(part, 'wb') as f:
                for chunk in req.raw.stream(2**16, decode_content=False):
                    f.write(chunk)
            size = req.headers.get('Content-Length')
        if size is not None and os.path.getsize(part) != int(size):
            raise requests.exceptions.ConnectionError(
                'Incomplete download of {0}'.format(url))
        os.replace(part, fn)
    except urllib3.exceptions.HTTPError as err:
        raise requests.exceptions.ConnectionError(err) from err
    finally:
        if os.path.exists(part):
            os.remove(part)

    return fn


def l_dipole(cgm_lat):

    return 1. / (np.cos(np.deg2rad(cgm_lat))**2.)


def load_station_coor(
        param: str = 'GILL',
        year: int = 2000,
        col: str = 'code',
        path=False):
    """
    Returns cooridinate information for station data located in the Stations folder.
        Values returned are geographic and geomagnetic latitude and longitude, declination,
        l-shell (dipole), mlt of magnetic midnight (UT), mlt at 0 UT, and year.

    Parameters
    ----------
    param : str, optional
        [description], by default 'GILL'
    year : int, optional
        [description], by default 2000
    col : str, optional
        [description], by default 'code'
    path : str, optional
        [description], by default Stations directory of main folder'
    """
    if not path:
        path = os.path.join(os.path.dirname(
            os.path.abspath(__file__)), 'Stations')

    # station yearly file
    fn = os.path.join(path, '{0:04d}_station_cgm.txt'.format(year))

    if not os.path.exists(fn):
        return None
    
    # read in station data
    stn_dat = pd.read_csv(fn)

    if param.upper() != 'ALL' and param != '*':
        stn_dat = stn_dat[stn_dat[col.lower()] == param.upper()
                        ].reset_index(drop=True)

    
    stn_dat['year'] = year

    return stn_dat

def load_station_geo(
        param: str = 'GILL',
        col: str = 'code',
        path=False):

    """
    Returns geographic cooridinate information for station data located in the Stations folder

    Parameters
    ----------
    param : str, optional
        [description], by default 'GILL'
    year : int, optional
        [description], by default 'code'
    path : str, optional
        [description], by default Stations directory of main folder'
    """

    if not path:
        path = os.path.join(os.path.dirname(
            os.path.abspath(__file__)), 'Stations')

    # station file
    fn = os.path.join(path, 'station_list.csv')

    if not os.path.exists(fn):
        return None

    # read in station data
    stn_dat = pd.read_csv(fn, header=None, skiprows=1, 
                     names = ['array','code','name','latitude','longitude'])

    if param.upper() != 'ALL' and param != '*':
        stn_dat = stn_dat[stn_dat[col.lower()] == param.upper()
                        ].reset_index(drop=True)

    return stn_dat