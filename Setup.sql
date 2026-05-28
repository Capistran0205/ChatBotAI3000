-- ============================================================
--  BASE DE DATOS: ChatBot
--  Basado en el Diagrama E-R proporcionado
--  Motor: MySQL 8.x
-- ============================================================

CREATE DATABASE IF NOT EXISTS chatbot_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE chatbot_db;

-- ===============================================================
-- TABLAS DE LAS ENTIDADES QUE MANEJA EL CHATBOOT AI3000
-- ===============================================================

-- ============================================================
--  TABLA: usuarios
--  Entidad base. Incluye la especialización (Son) de
--  Administrador y Cliente mediante el campo "tipo".
--  NombreCompleto es un atributo compuesto →
--  se descompone en columnas atómicas (buena práctica).
-- ============================================================
CREATE TABLE IF NOT EXISTS usuarios (
    id_usuario          INT             NOT NULL AUTO_INCREMENT,
    -- Atributo compuesto: NombreCompleto
    nombre              VARCHAR(80)     NOT NULL,
    primer_apellido     VARCHAR(80)     NOT NULL,
    segundo_apellido    VARCHAR(80)         NULL,
    -- Otros atributos simples
    nombre_usuario      VARCHAR(60)     NOT NULL UNIQUE,
    contrasena          VARCHAR(255)    NOT NULL,       -- guardar hash, nunca texto plano
    -- Especialización "Son": Administrador | Cliente
    tipo                ENUM('Administrador', 'Cliente') NOT NULL DEFAULT 'Cliente',
    -- Enum / Booleano
    estado              BOOLEAN      NOT NULL DEFAULT TRUE,  -- True=Activo, False=Inactivo
    -- Atributo compuesto: Fechas
    fecha_registro      DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    fecha_actualizacion DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP
                                        ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT pk_usuarios PRIMARY KEY (id_usuario)
) ENGINE=InnoDB;

DROP TABLE usuarios;

-- ============================================================
--  TABLA: acciones
--  Entidad independiente. Tipo y SistemaObjetivo son ENUMs
--  según el diagrama (relleno rojo).
-- ============================================================
CREATE TABLE IF NOT EXISTS acciones (
    id_accion           INT             NOT NULL AUTO_INCREMENT,
    descripcion         TEXT                NULL,
    proceso             VARCHAR(150)    NOT NULL,
    ruta_proceso        VARCHAR(300)    NOT NULL,
    -- Enums del diagrama
    tipo                ENUM(
                            'Adivina el número',
                            'Acción de sistema operativo'
                        )               NOT NULL,
    sistema_objetivo    ENUM(
                            'Multiplataforma',
                            'Windows',
                            'Linux'
                        )               NOT NULL DEFAULT 'Multiplataforma',
	estado 				BOOLEAN NOT NULL DEFAULT TRUE,
    -- Atributo compuesto: Fechas
    fecha_registro      DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    fecha_actualizacion DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP
                                        ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT pk_acciones PRIMARY KEY (id_accion)
) ENGINE=InnoDB;

DROP TABLE acciones;

-- ============================================================
--  TABLA: comandos
--  Relación "Asociado" con Acción (FK id_accion).
--  Relación "Registra"  con Usuarios (FK id_usuario →
--  el usuario que registró el comando).
-- ============================================================
CREATE TABLE IF NOT EXISTS comandos (
    id_comando          INT             NOT NULL AUTO_INCREMENT,
    id_accion           INT             NOT NULL,
    id_usuario          INT             NOT NULL,   -- FK: usuario que lo registra
    nombre              VARCHAR(100)    NOT NULL,
    estado              BOOLEAN      NOT NULL DEFAULT TRUE,  -- True=Activo, False=Inactivo
    -- Atributo compuesto: Fechas
    fecha_registro      DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    fecha_actualizacion DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP
                                        ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT pk_comandos   PRIMARY KEY (id_comando),
    CONSTRAINT fk_cmd_accion FOREIGN KEY (id_accion)
        REFERENCES acciones(id_accion)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT fk_cmd_usuario FOREIGN KEY (id_usuario)
        REFERENCES usuarios(id_usuario)
        ON UPDATE CASCADE
        ON DELETE RESTRICT
) ENGINE=InnoDB;

DROP TABLE comandos;

-- ============================================================
--  TABLA: peticiones
--  Relación "Solicita"  con Usuarios (FK id_usuario).
--  Relación "Asociado"  con Comandos (FK id_comando).
-- ============================================================
CREATE TABLE IF NOT EXISTS peticiones (
    id_peticion         INT             NOT NULL AUTO_INCREMENT,
    id_usuario          INT             NOT NULL,
    id_comando          INT             NOT NULL,
    texto_usuario       TEXT            NOT NULL,
    respuesta_bot       TEXT                NULL,
    estado              ENUM(
                            'Exitosa',
                            'Fallida',
                            'Cancelada'
                        )               NOT NULL DEFAULT 'Fallida',
    fecha_peticion      DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_peticiones     PRIMARY KEY (id_peticion),
    CONSTRAINT fk_pet_usuario    FOREIGN KEY (id_usuario)
        REFERENCES usuarios(id_usuario)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT fk_pet_comando    FOREIGN KEY (id_comando)
        REFERENCES comandos(id_comando)
        ON UPDATE CASCADE
        ON DELETE RESTRICT
) ENGINE=InnoDB;

-- Modificación para aceptar id comandos nulos
ALTER TABLE peticiones MODIFY COLUMN id_comando INT NULL;

DROP TABLE peticiones;

-- ========================================================================
-- DEFINICIÓN DE ROLES
-- ========================================================================
CREATE ROLE 'Administrador';
CREATE ROLE 'Cliente';

-- ========================================================================
-- DEFINICIÓN DE PRIVILEGIOS
-- ========================================================================
GRANT ALL PRIVILEGES ON chatbot_db.* TO 'Administrador';
GRANT INSERT, SELECT ON chatbot_db.peticiones TO 'Cliente';

-- Login: el repo de usuarios llama sp_login_usuario al iniciar sesión.
GRANT EXECUTE ON PROCEDURE chatbot_db.sp_login_usuario  TO 'Cliente';

-- Carga del catálogo al iniciar sesión (motor de inferencia + dropdown FK).
-- Cliente NO puede registrar/modificar/dar de baja acciones — solo consultar.
GRANT EXECUTE ON PROCEDURE chatbot_db.sp_consultar_comandos_peticiones   TO 'Cliente';
GRANT EXECUTE ON PROCEDURE chatbot_db.sp_consultar_comandos_peticiones   TO 'Administrador';

-- Peticiones: registrar (cada mensaje del chat) y consultar (Fase 5).
GRANT EXECUTE ON PROCEDURE chatbot_db.sp_registro_peticiones    TO 'Cliente';
GRANT EXECUTE ON PROCEDURE chatbot_db.sp_consultar_peticiones   TO 'Cliente';

REVOKE EXECUTE ON PROCEDURE chatbot_db.sp_consultar_comandos FROM 'Cliente';
REVOKE EXECUTE ON PROCEDURE chatbot_db.sp_consultar_acciones FROM 'Cliente';
FLUSH PRIVILEGES;


-- ============================================================
--  ÍNDICES adicionales (mejoran rendimiento en consultas)
-- ============================================================
CREATE INDEX idx_peticiones_usuario  ON peticiones(id_usuario);
CREATE INDEX idx_peticiones_comando  ON peticiones(id_comando);
CREATE INDEX idx_comandos_accion     ON comandos(id_accion);
CREATE INDEX idx_comandos_usuario    ON comandos(id_usuario); 

-- ========================================================================
-- PROCEDIMIENTOS ALMACENADOS (para almacenar lógica de negocio del CRUD)
-- ========================================================================

-- ========================================================================
-- PROCEDIMIENTO: sp_registro_usuarios
-- Este procedimiento se encarga de registrar en la tabla usuarios y también
-- de crearlos en el servidor de MySQL
-- Si es un administrador tendrá todos los privilegios completos en la bd
-- Si es un cliente tendrá solo privilegios de inserción y consulta para 
-- en la tabla peticiones. Esto con el fin de que al realizar la petición se guarde 
-- y se pueda consultar respectivamente 
-- ========================================================================
DELIMITER //

DROP PROCEDURE IF EXISTS sp_registro_usuarios; //

CREATE PROCEDURE sp_registro_usuarios(
    IN pa_nombre VARCHAR(80), 
    IN pa_primer_apellido VARCHAR(80), 
    IN pa_segundo_apellido VARCHAR(80), 
    IN pa_nombre_usuario VARCHAR(60), 
    IN pa_contrasena_hash VARCHAR(255),
    IN pa_contrasena_plana VARCHAR(255),
    IN pa_tipo VARCHAR(20),
    OUT pa_mensaje VARCHAR(100)
)
BEGIN
    DECLARE duplicados INT DEFAULT 0;
    
    -- Validar si el usuario ya existe
    SELECT COUNT(*) INTO duplicados 
    FROM usuarios
    WHERE nombre_usuario = pa_nombre_usuario;
    
    IF duplicados > 0 THEN
        SET pa_mensaje = 'ERROR: El nombre de usuario ya está registrado.';
    ELSE        
        -- 1. Registrar como nuevo usuario en MySQL
        SET @sqlUser = CONCAT('CREATE USER IF NOT EXISTS \'', pa_nombre_usuario, '\'@\'localhost\' IDENTIFIED BY \'', pa_contrasena_plana, '\'');
        PREPARE stmtUser FROM @sqlUser;
        EXECUTE stmtUser;
        DEALLOCATE PREPARE stmtUser;

        -- 2. Asignar privilegio basado en el tipo usando IF
        IF pa_tipo = 'Administrador' THEN
            SET @sqlGrant = CONCAT('GRANT \'Administrador\' TO \'', pa_nombre_usuario, '\'@\'localhost\'');
        ELSEIF pa_tipo = 'Cliente' THEN
            SET @sqlGrant = CONCAT('GRANT \'Cliente\' TO \'', pa_nombre_usuario, '\'@\'localhost\'');
        ELSE
            -- Por seguridad, si llega un tipo no reconocido, no asignamos nada o asignamos un rol base
            -- En este caso, lo forzamos a Cliente como medida preventiva
            SET @sqlGrant = CONCAT('GRANT \'Cliente\' TO \'', pa_nombre_usuario, '\'@\'localhost\'');
        END IF;

        PREPARE stmtGrant FROM @sqlGrant;
        EXECUTE stmtGrant;
        DEALLOCATE PREPARE stmtGrant;
        
        -- Activar el rol como default para que se aplique en cada login
        SET @sqlDefault = CONCAT('SET DEFAULT ROLE ALL TO \'', pa_nombre_usuario, '\'@\'localhost\'');
		PREPARE stmtDefault FROM @sqlDefault;
		EXECUTE stmtDefault;
		DEALLOCATE PREPARE stmtDefault;

        -- 3. Registrar en la tabla
        INSERT INTO usuarios (nombre, primer_apellido, segundo_apellido, nombre_usuario, contrasena, tipo) 
        VALUES (pa_nombre, pa_primer_apellido, pa_segundo_apellido, pa_nombre_usuario, pa_contrasena_hash, pa_tipo);

        -- 4. Mensaje de éxito
        SET pa_mensaje = CONCAT('Usuario ', pa_nombre_usuario, ' registrado correctamente como ', pa_tipo, '.');
        
        -- Recargar privilegios
        FLUSH PRIVILEGES;
    END IF;
END //

DELIMITER ;

-- ========================================================================
-- PROCEDIMIENTO: sp_modificacion_usuarios
-- Este procedimiento se encarga de modificar los registros en la tabla usuarios y también
-- de actualizarlos en el servidor de MySQL
-- ========================================================================
DELIMITER //
DROP PROCEDURE IF EXISTS sp_modificacion_usuarios; //

CREATE PROCEDURE sp_modificacion_usuarios(
    IN pa_id_usuario INT,
    IN pa_nombre VARCHAR(80), 
    IN pa_primer_apellido VARCHAR(80), 
    IN pa_segundo_apellido VARCHAR(80), 
    IN pa_nombre_usuario VARCHAR(60), 
    IN pa_contrasena_hash VARCHAR(255),
    IN pa_contrasena_plana VARCHAR(255),
    IN pa_tipo VARCHAR(20),
    OUT pa_mensaje VARCHAR(100)
)
BEGIN
    -- (La lógica de validación es la misma que ya teníamos)
    DECLARE v_existe INT DEFAULT 0;
    DECLARE v_nombre_actual VARCHAR(60);
    DECLARE v_tipo_actual VARCHAR(20);
    
    SELECT COUNT(*) INTO v_existe FROM usuarios WHERE id_usuario = pa_id_usuario;
    
    IF v_existe = 0 THEN
        SET pa_mensaje = 'ERROR: El usuario no existe.';
    ELSE
        SELECT nombre_usuario, tipo INTO v_nombre_actual, v_tipo_actual 
        FROM usuarios WHERE id_usuario = pa_id_usuario;

        UPDATE usuarios 
        SET nombre = pa_nombre, primer_apellido = pa_primer_apellido, segundo_apellido = pa_segundo_apellido,
            nombre_usuario = pa_nombre_usuario, contrasena = pa_contrasena_hash, tipo = pa_tipo
        WHERE id_usuario = pa_id_usuario;

        IF v_nombre_actual != pa_nombre_usuario THEN
            SET @sqlRename = CONCAT('RENAME USER \'', v_nombre_actual, '\'@\'localhost\' TO \'', pa_nombre_usuario, '\'@\'localhost\'');
            PREPARE stmtRename FROM @sqlRename; EXECUTE stmtRename; DEALLOCATE PREPARE stmtRename;
        END IF;

        SET @sqlPass = CONCAT('ALTER USER \'', pa_nombre_usuario, '\'@\'localhost\' IDENTIFIED BY \'', pa_contrasena_plana, '\'');
        PREPARE stmtPass FROM @sqlPass; EXECUTE stmtPass; DEALLOCATE PREPARE stmtPass;

        IF v_tipo_actual != pa_tipo THEN
            SET @sqlRevoke = CONCAT('REVOKE \'', v_tipo_actual, '\' FROM \'', pa_nombre_usuario, '\'@\'localhost\'');
            PREPARE stmtRevoke FROM @sqlRevoke; EXECUTE stmtRevoke; DEALLOCATE PREPARE stmtRevoke;
            SET @sqlGrant = CONCAT('GRANT \'', pa_tipo, '\' TO \'', pa_nombre_usuario, '\'@\'localhost\'');
            PREPARE stmtGrant FROM @sqlGrant; EXECUTE stmtGrant; DEALLOCATE PREPARE stmtGrant;
            
            -- Re-asignar el rol por defecto al nuevo rol
			SET @sqlDefault = CONCAT('SET DEFAULT ROLE ALL TO \'', pa_nombre_usuario, '\'@\'localhost\'');
			PREPARE stmtDefault FROM @sqlDefault;
			EXECUTE stmtDefault;
			DEALLOCATE PREPARE stmtDefault;
        END IF;

        FLUSH PRIVILEGES;
        SET pa_mensaje = 'Usuario actualizado íntegramente.';
    END IF;
END //
DELIMITER ;

-- ========================================================================
-- PROCEDIMIENTO: sp_baja_usuarios
-- Este procedimiento se encarga de borrar (inhabilitar) un registro de la tabla de clientes
-- No borra el registro solo cambio su estado en la tabla y bloquea su estado de acceso a MySQL
-- ========================================================================
DELIMITER //

DROP PROCEDURE IF EXISTS sp_baja_usuario; //

CREATE PROCEDURE sp_baja_usuario(
    IN pa_id_usuario INT,
    OUT pa_mensaje VARCHAR(100)
)
BEGIN
    DECLARE v_existe INT DEFAULT 0;
    DECLARE v_estado_actual BOOLEAN;
    DECLARE v_nombre_usuario VARCHAR(60);
    
    -- 1. Verificar si existe
    SELECT COUNT(*) INTO v_existe FROM usuarios WHERE id_usuario = pa_id_usuario;
    
    IF v_existe = 0 THEN
        SET pa_mensaje = 'ERROR: El usuario que intentas eliminar no existe.';
    ELSE
        -- 2. Extraer estado y nombre
        SELECT estado, nombre_usuario INTO v_estado_actual, v_nombre_usuario 
        FROM usuarios WHERE id_usuario = pa_id_usuario;

        IF v_estado_actual = FALSE THEN
            SET pa_mensaje = 'ERROR: El usuario ya se encuentra inactivo.';
        ELSE
            UPDATE usuarios SET estado = FALSE WHERE id_usuario = pa_id_usuario;
            
            SET @sqlLock = CONCAT('ALTER USER \'', v_nombre_usuario, '\'@\'localhost\' ACCOUNT LOCK');
            PREPARE stmtLock FROM @sqlLock; EXECUTE stmtLock; DEALLOCATE PREPARE stmtLock;
            
            FLUSH PRIVILEGES;
            SET pa_mensaje = CONCAT('Usuario ', v_nombre_usuario, ' desactivado correctamente.');
        END IF;
    END IF;
END //

DELIMITER ;

-- ========================================================================
-- PROCEDIMIENTO: sp_consulta_usuarios
-- Este procedimiento se encarga de obtener todos los registros de la tabla usuarios
-- Exceptuando a los que se encuentran borrados (inhabilitados)
-- ========================================================================
DELIMITER //

DROP PROCEDURE IF EXISTS sp_consultar_usuarios; //

CREATE PROCEDURE sp_consultar_usuarios(
    IN pa_id_usuario INT
)
BEGIN
    -- Evaluamos si recibimos un ID específico o un valor NULL
    IF pa_id_usuario IS NULL THEN
        -- Si es NULL, devolvemos TODOS los usuarios que estén activos
        SELECT 
            id_usuario,
            nombre,
            primer_apellido,
            segundo_apellido,
            nombre_usuario,
            tipo,
            estado,
            fecha_registro,
            fecha_actualizacion
        FROM usuarios
        WHERE estado = TRUE 
        AND tipo != 'Administrador';
    ELSE
        -- Si recibimos un ID, devolvemos únicamente a ese usuario (si está activo)
        SELECT 
            id_usuario,
            nombre,
            primer_apellido,
            segundo_apellido,
            nombre_usuario,
            tipo,
            estado,
            fecha_registro,
            fecha_actualizacion
        FROM usuarios
        WHERE id_usuario = pa_id_usuario 
          AND estado = TRUE
          AND tipo != 'Administrador';
    END IF;
END //

DELIMITER ;

-- ========================================================================
-- PROCEDIMIENTO: sp_registro_acciones
-- Este procedimiento almacenado se encarga de registrar acciones que realizará el chatbot y 
-- en función del tipo asignado asignara valores por defecto:
-- Si tipo es 'Adivina el número' entonces no se debe asignar un proceso, una ruta
-- y el sistema objetivo por defecto será Multiplataforma.
-- ========================================================================
DELIMITER //

DROP PROCEDURE IF EXISTS sp_registro_acciones; //

CREATE PROCEDURE sp_registro_acciones(
    IN pa_descripcion TEXT,
    IN pa_proceso VARCHAR(150),
    IN pa_ruta_proceso VARCHAR(300),
    IN pa_tipo VARCHAR(50),
    IN pa_sistema_objetivo VARCHAR(50),
    OUT pa_mensaje VARCHAR(100)
)
BEGIN
    -- Variable de control para saber si todo está correcto antes de insertar
    DECLARE v_puede_insertar BOOLEAN DEFAULT TRUE;

    -- 1. Reglas para 'Adivina el número'
    IF pa_tipo = 'Adivina el número' THEN
        SET pa_proceso = 'N/A';
        SET pa_ruta_proceso = 'N/A';
        SET pa_sistema_objetivo = 'Multiplataforma';
        
    -- 2. Validaciones para 'Acción de sistema operativo'
    ELSEIF pa_tipo = 'Acción de sistema operativo' THEN
        
        -- Verificamos si son nulos o si, quitando los espacios, quedan vacíos
        IF pa_proceso IS NULL OR TRIM(pa_proceso) = '' THEN
            SET pa_mensaje = 'ERROR: El campo "proceso" no puede estar vacío.';
            SET v_puede_insertar = FALSE;
            
        ELSEIF pa_ruta_proceso IS NULL OR TRIM(pa_ruta_proceso) = '' THEN
            SET pa_mensaje = 'ERROR: El campo "ruta_proceso" no puede estar vacío.';
            SET v_puede_insertar = FALSE;
            
        ELSEIF pa_sistema_objetivo IS NULL OR TRIM(pa_sistema_objetivo) = '' THEN
            SET pa_mensaje = 'ERROR: El "sistema_objetivo" no puede estar vacío.';
            SET v_puede_insertar = FALSE;
        END IF;

    -- 3. Por si llega un tipo completamente desconocido
    ELSE
        SET pa_mensaje = 'ERROR: Tipo de acción no válido.';
        SET v_puede_insertar = FALSE;
    END IF;

    -- 4. Inserción segura si pasó todas las pruebas
    IF v_puede_insertar = TRUE THEN
        INSERT INTO acciones (
            descripcion, 
            proceso, 
            ruta_proceso, 
            tipo, 
            sistema_objetivo
        ) 
        VALUES (
            pa_descripcion, 
            pa_proceso, 
            pa_ruta_proceso, 
            pa_tipo, 
            pa_sistema_objetivo
        );

        -- Respuesta de éxito
        SET pa_mensaje = 'Acción registrada con éxito.';
    END IF;
    
END //

DELIMITER ;

-- ========================================================================
-- PROCEDIMIENTO: sp_modificacion_acciones
-- Este procedimiento almacenado se encarga de modificar acciones registradas previamente y 
-- en función del tipo que se requiera reasignar se asignara los valores por defecto:
-- Si tipo es 'Adivina el número' entonces no se debe asignar un proceso, una ruta
-- y el sistema objetivo por defecto será Multiplataforma.
-- ========================================================================
DELIMITER //

DROP PROCEDURE IF EXISTS sp_modificacion_acciones; //

CREATE PROCEDURE sp_modificacion_acciones(
    IN pa_id_accion INT,
    IN pa_descripcion TEXT,
    IN pa_proceso VARCHAR(150),
    IN pa_ruta_proceso VARCHAR(300),
    IN pa_tipo VARCHAR(50),
    IN pa_sistema_objetivo VARCHAR(50),
    OUT pa_mensaje VARCHAR(100)
)
BEGIN
    DECLARE v_existe INT DEFAULT 0;
    DECLARE v_puede_actualizar BOOLEAN DEFAULT TRUE;

    -- 1. Verificar si la acción existe en la base de datos
    SELECT COUNT(*) INTO v_existe FROM acciones WHERE id_accion = pa_id_accion;

    IF v_existe = 0 THEN
        SET pa_mensaje = 'ERROR: La acción que intentas modificar no existe.';
        SET v_puede_actualizar = FALSE;
    ELSE
        -- 2. Reglas de negocio para 'Adivina el número'
        IF pa_tipo = 'Adivina el número' THEN
            SET pa_proceso = 'N/A';
            SET pa_ruta_proceso = 'N/A';
            SET pa_sistema_objetivo = 'Multiplataforma';
            
        -- 3. Validaciones para 'Acción de sistema operativo'
        ELSEIF pa_tipo = 'Acción de sistema operativo' THEN
            
            IF pa_proceso IS NULL OR TRIM(pa_proceso) = '' THEN
                SET pa_mensaje = 'ERROR: El campo "proceso" no puede estar vacío.';
                SET v_puede_actualizar = FALSE;
                
            ELSEIF pa_ruta_proceso IS NULL OR TRIM(pa_ruta_proceso) = '' THEN
                SET pa_mensaje = 'ERROR: El campo "ruta_proceso" no puede estar vacío.';
                SET v_puede_actualizar = FALSE;
                
            ELSEIF pa_sistema_objetivo IS NULL OR TRIM(pa_sistema_objetivo) = '' THEN
                SET pa_mensaje = 'ERROR: El "sistema_objetivo" no puede estar vacío.';
                SET v_puede_actualizar = FALSE;
            END IF;

        -- 4. Por si se envía un tipo desconocido
        ELSE
            SET pa_mensaje = 'ERROR: Tipo de acción no válido.';
            SET v_puede_actualizar = FALSE;
        END IF;
    END IF;

    -- 5. Ejecutar la actualización si todas las validaciones pasaron
    IF v_puede_actualizar = TRUE THEN
        UPDATE acciones 
        SET descripcion = pa_descripcion,
            proceso = pa_proceso,
            ruta_proceso = pa_ruta_proceso,
            tipo = pa_tipo,
            sistema_objetivo = pa_sistema_objetivo
            -- No actualizamos 'estado' aquí, eso se maneja en el borrado lógico
            -- Tampoco 'fecha_actualizacion', MySQL lo hace solo
        WHERE id_accion = pa_id_accion;

        SET pa_mensaje = 'Acción modificada con éxito.';
    END IF;
    
END //

DELIMITER ;

-- ========================================================================
-- PROCEDIMIENTO: sp_baja_acciones
-- Este procedimiento almacenado se encarga de eliminar (inhabilitar) acciones registradas previamente
-- En caso de una doble activación tiene un condicional extra para validar la actualización del estado
-- del registro.
-- ========================================================================
DELIMITER //

DROP PROCEDURE IF EXISTS sp_baja_acciones; //

CREATE PROCEDURE sp_baja_acciones(
    IN pa_id_accion INT,
    OUT pa_mensaje VARCHAR(100)
)
BEGIN
    DECLARE v_existe INT DEFAULT 0;
    DECLARE v_estado BOOLEAN;
    
    -- 1. Verificar si la acción existe y conocer su estado actual
    SELECT COUNT(*) INTO v_existe
	FROM acciones
	WHERE id_accion = pa_id_accion;

	IF v_existe = 0 THEN
		SET pa_mensaje = 'ERROR: La acción no existe.';
	ELSE
		-- Ahora sí lee el estado por separado
		SELECT estado INTO v_estado
		FROM acciones
		WHERE id_accion = pa_id_accion;

		IF v_estado = FALSE THEN
			SET pa_mensaje = 'ERROR: La acción ya está dada de baja.';
		ELSE
			UPDATE acciones
			   SET estado = FALSE,
				   fecha_actualizacion = NOW()
			 WHERE id_accion = pa_id_accion;
			SET pa_mensaje = 'Acción dada de baja correctamente.';
		END IF;
	END IF;
END //

DELIMITER ;

-- ========================================================================
-- PROCEDIMIENTO: sp_consulta_acciones
-- Este procedimiento se encarga de obtener todos los registros de la tabla acciones
-- Exceptuando a los que se encuentran borrados (inhabilitados)
-- ========================================================================
DELIMITER //

DROP PROCEDURE IF EXISTS sp_consulta_acciones; //

CREATE PROCEDURE sp_consultar_acciones(
    IN pa_id_accion INT
)
BEGIN
    -- Evaluamos si se recibió un ID o un valor nulo
    IF pa_id_accion IS NULL THEN
        -- Si es NULL, consultamos todas las acciones que no han sido dadas de baja
        SELECT 
            id_accion,
            descripcion,
            proceso,
            ruta_proceso,
            tipo,
            sistema_objetivo,
            estado,
            fecha_registro,
            fecha_actualizacion
        FROM acciones
        WHERE estado = TRUE;
    ELSE
        -- Si se proporciona un ID, buscamos solo ese registro específico (si está activo)
        SELECT 
            id_accion,
            descripcion,
            proceso,
            ruta_proceso,
            tipo,
            sistema_objetivo,
            estado,
            fecha_registro,
            fecha_actualizacion
        FROM acciones
        WHERE id_accion = pa_id_accion 
          AND estado = TRUE;
    END IF;
END //

DELIMITER ;

-- ========================================================================
-- PROCEDIMIENTO: sp_registro_comandos
-- Este procedimiento almacenado se encarga de registrar comandos que contienen un acción específica
-- a ser ejecutada por el chatbot
-- Se valida que el nombre asociado no sea nulo o vacío para poder realizar el registro
-- ========================================================================
DELIMITER //

DROP PROCEDURE IF EXISTS sp_registro_comandos; //

CREATE PROCEDURE sp_registro_comandos(
    IN pa_id_accion INT,
    IN pa_id_usuario INT,
    IN pa_nombre VARCHAR(100),
    OUT pa_mensaje VARCHAR(100)
)
BEGIN
    -- 1. Validación estricta para el nombre del comando
    IF pa_nombre IS NULL OR TRIM(pa_nombre) = '' THEN
        SET pa_mensaje = 'ERROR: El nombre del comando no puede estar vacío.';
    ELSE
        -- 2. Si pasa la validación, insertamos el registro
        INSERT INTO comandos (
            id_accion, 
            id_usuario, 
            nombre
        ) 
        VALUES (
            pa_id_accion, 
            pa_id_usuario, 
            pa_nombre
        );

        -- Respuesta de éxito
        SET pa_mensaje = 'Comando registrado con éxito.';
    END IF;
    
END //

DELIMITER ;

-- ========================================================================
-- PROCEDIMIENTO: sp_modificacion_comandos
-- Este procedimiento almacenado se encarga de modificar comandos registrados previamente
-- Donde se evaluá su existencia y que el nuevo nombre no venga vacío
-- ========================================================================
DELIMITER //

DROP PROCEDURE IF EXISTS sp_modificacion_comandos; //

CREATE PROCEDURE sp_modificacion_comandos(
    IN pa_id_comando INT,
    IN pa_id_accion INT,
    IN pa_id_usuario INT,
    IN pa_nombre VARCHAR(100),
    OUT pa_mensaje VARCHAR(100)
)
BEGIN
    DECLARE v_existe INT DEFAULT 0;

    -- 1. Verificar si el comando existe en la base de datos
    SELECT COUNT(*) INTO v_existe FROM comandos WHERE id_comando = pa_id_comando;

    IF v_existe = 0 THEN
        SET pa_mensaje = 'ERROR: El comando que intentas modificar no existe.';
        
    -- 2. Validación estricta para el nombre
    ELSEIF pa_nombre IS NULL OR TRIM(pa_nombre) = '' THEN
        SET pa_mensaje = 'ERROR: El nombre del comando no puede estar vacío.';
        
    -- 3. Si todo está en orden, ejecutamos la actualización
    ELSE
        UPDATE comandos 
        SET id_accion = pa_id_accion,
            id_usuario = pa_id_usuario,
            nombre = pa_nombre
            -- Las fechas de actualización se gestionan solas
        WHERE id_comando = pa_id_comando;

        SET pa_mensaje = 'Comando modificado con éxito.';
    END IF;
    
END //

DELIMITER ;

-- ========================================================================
-- PROCEDIMIENTO: sp_baja_comandos
-- Este procedimiento almacenado se encarga de eliminar (inhabilitar) comandos registrados previamente
-- En caso de una doble activación tiene un condicional extra para validar la actualización del estado
-- del registro.
-- ========================================================================
DELIMITER //

DROP PROCEDURE IF EXISTS sp_baja_comandos //

CREATE PROCEDURE sp_baja_comandos(
    IN pa_id_comando INT,
    OUT pa_mensaje VARCHAR(100)
)
BEGIN
    DECLARE v_existe INT DEFAULT 0;
    DECLARE v_estado_actual BOOLEAN;

    -- 1. Verificar existencia
    SELECT COUNT(*) INTO v_existe
    FROM comandos
    WHERE id_comando = pa_id_comando;

    IF v_existe = 0 THEN
        SET pa_mensaje = 'ERROR: El comando que intentas dar de baja no existe.';
    ELSE
        -- 2. Ahora sí leer el estado por separado
        SELECT estado INTO v_estado_actual
        FROM comandos
        WHERE id_comando = pa_id_comando;

        IF v_estado_actual = FALSE THEN
            SET pa_mensaje = 'ERROR: Este comando ya se encuentra inactivo previamente.';
        ELSE
            UPDATE comandos
               SET estado = FALSE,
                   fecha_actualizacion = NOW()
             WHERE id_comando = pa_id_comando;
            SET pa_mensaje = 'Comando dado de baja correctamente.';
        END IF;
    END IF;
END //

DELIMITER ;


-- ========================================================================
-- PROCEDIMIENTO: sp_consulta_comandos
-- Este procedimiento se encarga de obtener todos los registros de la tabla comandos
-- Exceptuando a los que se encuentran borrados (inhabilitados)
-- ========================================================================
DELIMITER //

DROP PROCEDURE IF EXISTS sp_consultar_comandos; //

CREATE PROCEDURE sp_consultar_comandos(
    IN pa_id_comando INT
)
BEGIN
    -- Evaluamos si se recibió un ID o un valor nulo
    IF pa_id_comando IS NULL THEN
        -- Si es NULL, consultamos todos los comandos activos
        SELECT 
            c.id_comando,
            c.id_accion,
            a.descripcion,
            c.id_usuario,
            CONCAT_WS(u.nombre, u.primer_apellido, "|", u.nombre_usuario) AS usuario,
            c.nombre,
            c.estado,
            c.fecha_registro,
            c.fecha_actualizacion
        FROM comandos AS c
        INNER JOIN usuarios AS u
        ON c.id_usuario = u.id_usuario
        INNER JOIN acciones AS a
        ON c.id_accion = a.id_accion
        WHERE c.estado = TRUE AND a.estado = TRUE;
    ELSE
        -- Si se proporciona un ID, buscamos solo ese comando en específico
        SELECT 
			c.id_comando,
            c.id_accion,
            a.descripcion,
            c.id_usuario,
            CONCAT_WS(u.nombre, u.primer_apellido, "|", u.nombre_usuario) AS usuario,
            c.nombre,
            c.estado,
            c.fecha_registro,
            c.fecha_actualizacion
        FROM comandos AS c
        INNER JOIN usuarios AS u
        ON c.id_usuario = u.id_usuario
        INNER JOIN acciones AS a
        ON c.id_accion = a.id_accion
        WHERE c.id_comando = pa_id_comando 
          AND c.estado = TRUE AND a.estado = TRUE;
    END IF;
END //

DELIMITER ;

-- ========================================================================
-- PROCEDIMIENTO: sp_consulta_comandos_peticion
-- Este procedimiento se encarga de obtener todos los registros de la tabla comandos
-- Exceptuando a los que se encuentran borrados (inhabilitados)
-- ========================================================================
DELIMITER //

DROP PROCEDURE IF EXISTS sp_consultar_comandos_peticiones; //

CREATE PROCEDURE sp_consultar_comandos_peticiones(
    IN pa_id_comando INT
)
BEGIN
    IF pa_id_comando IS NULL THEN
        SELECT
            c.id_comando,
            c.id_accion,
            c.nombre
        FROM comandos AS c
        INNER JOIN acciones AS a
            ON c.id_accion = a.id_accion
        WHERE c.estado = TRUE AND a.estado = TRUE;
    ELSE
        SELECT
            c.id_comando,
            c.id_accion,
            c.nombre
        FROM comandos AS c
        INNER JOIN acciones AS a
            ON c.id_accion = a.id_accion
        WHERE c.id_comando = pa_id_comando
          AND c.estado = TRUE AND a.estado = TRUE;
    END IF;
END //

DELIMITER ;

-- ========================================================================
-- PROCEDIMIENTO: sp_registro_peticiones
-- Este procedimiento almacenado se encarga de registrar las peticiones que se hagan al chatbot
-- ========================================================================
DELIMITER //

DROP PROCEDURE IF EXISTS sp_registro_peticiones //

CREATE PROCEDURE sp_registro_peticiones(
    IN pa_id_usuario     INT,
    IN pa_id_comando     INT,
    IN pa_texto_usuario  TEXT,
    IN pa_respuesta_bot  TEXT,
    IN pa_estado         VARCHAR(20),
    OUT pa_mensaje       VARCHAR(100)
)
BEGIN
    IF pa_texto_usuario IS NULL OR TRIM(pa_texto_usuario) = '' THEN
        SET pa_mensaje = 'ERROR: El texto del usuario no puede estar vacío.';
    ELSEIF pa_estado IS NULL OR TRIM(pa_estado) = '' THEN
        SET pa_mensaje = 'ERROR: El estado de la petición no puede estar vacío.';
    ELSE
        INSERT INTO peticiones (
            id_usuario, id_comando, texto_usuario, respuesta_bot, estado
        ) VALUES (
            pa_id_usuario, pa_id_comando, pa_texto_usuario, pa_respuesta_bot, pa_estado
        );
        SET pa_mensaje = 'Petición registrada con éxito.';
    END IF;
END //

DELIMITER ;

-- ========================================================================
-- sp_consultar_peticiones
-- Filtros opcionales (NULL = no aplicar): id_peticion, id_usuario, estado.
-- Admin: llamar con id_usuario=NULL para ver TODO.
-- Cliente: llamar con id_usuario=ID_SESION para ver solo lo suyo.
-- JOIN trae usuario_display (CONCAT) y comando_display (LEFT JOIN porque puede ser NULL).
-- ========================================================================
DELIMITER //

DROP PROCEDURE IF EXISTS sp_consultar_peticiones //

CREATE PROCEDURE sp_consultar_peticiones(
    IN pa_id_peticion INT,
    IN pa_id_usuario  INT,
    IN pa_estado      VARCHAR(20)
)
BEGIN
    SELECT
        p.id_peticion,
        p.id_usuario,
        CONCAT(u.nombre, ' ', u.primer_apellido) AS usuario_display,
        p.id_comando,
        COALESCE(c.nombre, '[sin comando]')      AS comando_display,
        p.texto_usuario,
        p.respuesta_bot,
        p.estado,
        p.fecha_peticion
    FROM peticiones p
    INNER JOIN usuarios u ON p.id_usuario = u.id_usuario
    LEFT  JOIN comandos c ON p.id_comando = c.id_comando
    WHERE (pa_id_peticion IS NULL OR p.id_peticion = pa_id_peticion)
      AND (pa_id_usuario  IS NULL OR p.id_usuario  = pa_id_usuario)
      AND (pa_estado IS NULL OR TRIM(pa_estado) = '' OR p.estado = pa_estado)
    ORDER BY p.fecha_peticion DESC;
END //

DELIMITER ;

-- ========================================================================
-- PROCEDIMIENTO: sp_login_usuario
-- Este procedimiento se encarga de realizar el login correspondiente para el usuario
-- En caso de ser éxitoso permitirá a la aplicación cambiar el usuario y reconectarse al servidor nuevamente
-- con el fin de aplicar los permisos previamente establecidos en los roles
-- ========================================================================
DELIMITER //
DROP PROCEDURE IF EXISTS sp_login_usuario; //

CREATE PROCEDURE sp_login_usuario(
    IN pa_nombre_usuario VARCHAR(60),
    OUT pa_id_usuario INT,
    OUT pa_tipo VARCHAR(20),
    OUT pa_hash_bd VARCHAR(255),  -- Devolvemos el Hash a Python
    OUT pa_mensaje VARCHAR(100)
)
BEGIN
    DECLARE v_existe INT DEFAULT 0;
    DECLARE v_estado BOOLEAN;
    
    SET pa_id_usuario = NULL;
    SET pa_tipo = NULL;
    SET pa_hash_bd = NULL;

    SELECT COUNT(*) INTO v_existe FROM usuarios WHERE nombre_usuario = pa_nombre_usuario;

    IF v_existe = 0 THEN
        SET pa_mensaje = 'ERROR: El usuario no existe.';
    ELSE
        -- Extraemos el hash guardado en la tabla
        SELECT id_usuario, tipo, estado, contrasena
        INTO pa_id_usuario, pa_tipo, v_estado, pa_hash_bd
        FROM usuarios WHERE nombre_usuario = pa_nombre_usuario;
        
        IF v_estado = FALSE THEN
            SET pa_mensaje = 'ERROR: Esta cuenta se encuentra inactiva.';
            SET pa_id_usuario = NULL; SET pa_tipo = NULL; SET pa_hash_bd = NULL;
        ELSE
            SET pa_mensaje = 'Usuario encontrado.';
        END IF;
    END IF;
END //
DELIMITER ;