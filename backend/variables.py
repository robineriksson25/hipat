import dataclasses as dc


@dc.dataclass(frozen=True)
class VarDef:
    """Definition of a navigation variable linking estimation, error, and SD fields."""
    title: str
    sep: str
    estim: str
    sd: str
    descr: str


VAR_DEFS = {

    # -- PVA --------------------------
    # ---------------------------------
    'latitude': VarDef(
        title='Latitude',
        sep='northingSep',
        estim='latitude',
        sd='northingSd',
        descr=''
    ),
    'longitude': VarDef(
        title='Longitude',
        sep='eastingSep',
        estim='longitude',
        sd='eastingSd',
        descr=''
    ),
    'altitude': VarDef(
        title='Altitude',
        sep='verticalSep',
        estim='orthometricHeight',
        sd='heightSd',
        descr=''
    ),
    'heading': VarDef(
        title='Heading',
        sep='headingSep',
        estim='heading',
        sd='headingSd',
        descr=''
    ),
    'roll': VarDef(
        title='Roll',
        sep='rollSep',
        estim='roll',
        sd='rollSd',
        descr=''
    ),
    'pitch': VarDef(
        title='Pitch',
        sep='pitchSep',
        estim='pitch',
        sd='pitchSd',
        descr=''
    ),
    'speedNorth': VarDef(
        title='North speed',
        sep='speedNorthSep',
        estim='speedNorth',
        sd='speedNorthSd',
        descr=''
    ),
    'speedEast': VarDef(
        title='East speed',
        sep='speedEastSep',
        estim='speedEast',
        sd='speedEastSd',
        descr=''
    ),
    'speedVertical': VarDef(
        title='Vertical speed',
        sep='speedVerticalSep',
        estim='speedVertical',
        sd='speedVerticalSd',
        descr=''
    ),

    # -- GYRO -------------------------
    # ---------------------------------
    'gyroXv1Bias': VarDef(
        title='Gyro. 1 bias',
        sep='',
        estim='gyroXv1Bias',
        sd='gyroXv1BiasSd',
        descr=''
    ),
    'gyroXv2Bias': VarDef(
        title='Gyro. 2 bias',
        sep='',
        estim='gyroXv2Bias',
        sd='gyroXv2BiasSd',
        descr=''
    ),
    'gyroXv3Bias': VarDef(
        title='Gyro. 3 bias',
        sep='',
        estim='gyroXv3Bias',
        sd='gyroXv3BiasSd',
        descr=''
    ),
    'gyroXv1ScaleFactor': VarDef(
        title='Gyro. 1 scale factor',
        sep='',
        estim='gyroXv1ScaleFactor',
        sd='gyroXv1ScaleFactorSd',
        descr=''
    ),
    'gyroXv2ScaleFactor': VarDef(
        title='Gyro. 2 scale factor',
        sep='',
        estim='gyroXv2ScaleFactor',
        sd='gyroXv2ScaleFactorSd',
        descr=''
    ),
    'gyroXv3ScaleFactor': VarDef(
        title='Gyro. 3 scale factor',
        sep='',
        estim='gyroXv3ScaleFactor',
        sd='gyroXv3ScaleFactorSd',
        descr=''
    ),
    'Gyro_Misal_Kappa1': VarDef(
        title='Gyro. 1 non-orthogonality',
        sep='',
        estim='Gyro_Misal_Kappa1',
        sd='Gyro_Misal_Kappa1StdDev',
        descr=''
    ),
    'Gyro_Misal_Kappa2': VarDef(
        title='Gyro. 2 non-orthogonality',
        sep='',
        estim='Gyro_Misal_Kappa2',
        sd='Gyro_Misal_Kappa2StdDev',
        descr=''
    ),
    'Gyro_Misal_Kappa3': VarDef(
        title='Gyro. 3 non-orthogonality',
        sep='',
        estim='Gyro_Misal_Kappa3',
        sd='Gyro_Misal_Kappa3StdDev',
        descr=''
    ),
    'gyroXBiasTimeCorr1': VarDef(
        title='Gyro. 1 time corr. bias',
        sep='',
        estim='gyroXBiasTimeCorr1',
        sd='gyroXBiasTimeCorr1Sd',
        descr=''
    ),
    'gyroYBiasTimeCorr1': VarDef(
        title='Gyro. 2 time corr. bias',
        sep='',
        estim='gyroYBiasTimeCorr1',
        sd='gyroYBiasTimeCorr1Sd',
        descr=''
    ),
    'gyroZBiasTimeCorr1': VarDef(
        title='Gyro. 3 time corr. bias',
        sep='',
        estim='gyroZBiasTimeCorr1',
        sd='gyroZBiasTimeCorr1Sd',
        descr=''
    ),

    # -- ACC --------------------------
    # ---------------------------------
    'accXv1Bias': VarDef(
        title='Acc.  1 bias',
        sep='',  # No corresponding sep value
        estim='accXv1Bias',
        sd='accXv1BiasSd',
        descr=''
    ),
    'accXv2Bias': VarDef(
        title='Acc.  2 bias',
        sep='',
        estim='accXv2Bias',
        sd='accXv2BiasSd',
        descr=''
    ),
    'accXv3Bias': VarDef(
        title='Acc.  3 bias',
        sep='',
        estim='accXv3Bias',
        sd='accXv3BiasSd',
        descr=''
    ),
    'accXBiasTimeCorr1': VarDef(
        title='Acc.  1 time corr. bias',
        sep='',
        estim='accXBiasTimeCorr1',
        sd='accXBiasTimeCorr1Sd',
        descr=''
    ),
    'accYBiasTimeCorr1': VarDef(
        title='Acc.  2 time corr. bias',
        sep='',
        estim='accYBiasTimeCorr1',
        sd='accYBiasTimeCorr1Sd',
        descr=''
    ),
    'accZBiasTimeCorr1': VarDef(
        title='Acc.  3 time corr. bias',
        sep='',
        estim='accZBiasTimeCorr1',
        sd='accZBiasTimeCorr1Sd',
        descr=''
    ),

    # -- ENV --------------------------
    # ---------------------------------
    'gravityAnomaly': VarDef(
        title='Gravity anomaly',
        sep='',
        estim='gravityAnomaly',
        sd='gravityAnomalySd',
        descr=''
    ),
    'verticalDeflectionNorth': VarDef(
        title='Deviation of vertical north',
        sep='',
        estim='verticalDeflectionNorth',
        sd='verticalDeflectionNorthSd',
        descr=''
    ),
    'verticalDeflectionWest': VarDef(
        title='Deviation of vertical west',
        sep='',
        estim='verticalDeflectionWest',
        sd='verticalDeflectionWestSd',
        descr=''
    ),
    'ellipsoidHeight': VarDef(
        title='EllipsoidHeight',
        sep='verticalSep',
        estim='ellipsoidHeight',
        sd='heightSd',
        descr=''
    ),
    'orthometricHeight': VarDef(
        title='OrthometricHeight',
        sep='verticalSep',
        estim='orthometricHeight',
        sd='heightSd',
        descr=''
    ),
    'northing': VarDef(
        title='Northing',
        sep='northingSep',
        estim='latitude',
        sd='northingSd',
        descr=''
    ),
    'easting': VarDef(
        title='Easting',
        sep='eastingSep',
        estim='longitude',
        sd='eastingSd',
        descr=''
    ),
}


VAR_DEFS_PVA = {v: VAR_DEFS[v] for v in ("latitude", "longitude", "altitude",
                                      "heading", "roll", "pitch", "speedNorth",
                                      "speedEast", "speedVertical")}