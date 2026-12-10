CREATE TABLE IF NOT EXISTS creditos_uc_ejemplo.auditoria.control_retiros_snapshot (
    id_solicitud STRING NOT NULL,
    nombre_archivo STRING NOT NULL,
    ruta_canonica STRING NOT NULL,
    sha256 STRING NOT NULL,
    size_bytes BIGINT NOT NULL,
    id_inventario STRING NOT NULL,
    aprobador STRING NOT NULL,
    fecha_aprobacion TIMESTAMP NOT NULL,
    intento STRING,
    id_ejecucion_job STRING,
    exclusion_activa BOOLEAN NOT NULL,
    plan STRING,
    version_bronze BIGINT,
    version_silver BIGINT,
    version_gold BIGINT,
    version_silver_consumida BIGINT
)
USING DELTA
COMMENT 'Aprobación y evidencia por solicitud. Una exclusión activa identifica ruta_canonica y sha256.'
DEFAULT COLLATION UTF8_BINARY
TBLPROPERTIES ('delta.isolationLevel' = 'Serializable', 'delta.enableDeletionVectors' = 'false');
