-- Requiere que el catálogo creditos_uc_ejemplo y el esquema auditoria existan.
-- El inicializador valida la tabla antes de agregar la restricción si aún falta.
CREATE TABLE IF NOT EXISTS creditos_uc_ejemplo.auditoria.solicitudes_eliminacion (
    id_solicitud STRING NOT NULL COMMENT 'Identificador UUID de la solicitud.',
    nombre_archivo STRING NOT NULL COMMENT 'Nombre original del CSV canónico seleccionado.',
    ruta_canonica STRING NOT NULL COMMENT 'Ruta relativa al Volume data_input.',
    sha256_solicitado STRING COMMENT 'SHA-256 del CSV al registrar; nulo en solicitudes históricas.',
    motivo STRING NOT NULL COMMENT 'Justificación de la solicitud de eliminación.',
    solicitante STRING NOT NULL COMMENT 'Identidad autenticada que registra la solicitud.',
    fecha_solicitud TIMESTAMP NOT NULL COMMENT 'Instante de registro recibido en UTC.',
    estado STRING NOT NULL COMMENT 'PENDIENTE, EN_PROCESO, COMPLETADA, ERROR o CANCELADA.',
    fecha_actualizacion TIMESTAMP NOT NULL COMMENT 'Instante de la última actualización del estado.',
    detalle STRING COMMENT 'Resultado o explicación de la última transición de procesamiento.'
)
USING DELTA
COMMENT 'Solicitudes de eliminación de archivos canónicos. Su registro no elimina datos.'
DEFAULT COLLATION UTF8_BINARY
TBLPROPERTIES (
    'delta.isolationLevel' = 'Serializable',
    'delta.enableDeletionVectors' = 'false'
);

-- Ejecutar esta sentencia solo si la restricción todavía no existe.
ALTER TABLE creditos_uc_ejemplo.auditoria.solicitudes_eliminacion
ADD CONSTRAINT solicitud_estado_valido
CHECK (estado IN ('PENDIENTE', 'EN_PROCESO', 'COMPLETADA', 'ERROR', 'CANCELADA'));
