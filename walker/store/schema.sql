PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS mundo (
  id TEXT PRIMARY KEY,
  nombre TEXT NOT NULL,
  premisa TEXT,
  calendario_id TEXT,
  generos TEXT NOT NULL DEFAULT '[]',   -- JSON: ['fantasia','maritimo_aventura']
  tono TEXT,
  escala TEXT,
  creado_en TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Ontología dinámica: cada mundo define sus tipos y relaciones
CREATE TABLE IF NOT EXISTS tipo_entidad (
  id TEXT PRIMARY KEY,
  padre TEXT REFERENCES tipo_entidad(id),
  descripcion TEXT NOT NULL,
  esquema_atributos TEXT NOT NULL DEFAULT '{}',
  temporal INTEGER NOT NULL DEFAULT 1,
  origen TEXT
);

CREATE TABLE IF NOT EXISTS predicado (
  id TEXT PRIMARY KEY,
  sujeto_tipos TEXT NOT NULL,           -- JSON: tipos permitidos (incluye herencia)
  objeto_tipos TEXT,                    -- JSON o NULL si el valor es literal
  cardinalidad TEXT NOT NULL DEFAULT 'n' CHECK (cardinalidad IN ('1','n')),
  funcional_en TEXT NOT NULL DEFAULT 'sujeto' CHECK (funcional_en IN ('sujeto','objeto','ambos')),
  simetrico INTEGER NOT NULL DEFAULT 0,
  inverso TEXT,
  descripcion TEXT,
  origen TEXT
);

CREATE TABLE IF NOT EXISTS entidad (
  id TEXT PRIMARY KEY,
  tipo TEXT NOT NULL REFERENCES tipo_entidad(id),
  nombre TEXT NOT NULL,
  resumen TEXT NOT NULL,
  atributos TEXT NOT NULL DEFAULT '{}',
  nace_en INTEGER,
  muere_en INTEGER,
  estado TEXT NOT NULL DEFAULT 'canon' CHECK (estado IN ('canon','borrador','retirado')),
  creado_por TEXT,
  version INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS hecho (
  id TEXT PRIMARY KEY,
  sujeto_id TEXT NOT NULL REFERENCES entidad(id),
  predicado TEXT NOT NULL REFERENCES predicado(id),
  objeto_id TEXT REFERENCES entidad(id),
  valor TEXT,
  valido_desde INTEGER,
  valido_hasta INTEGER,
  fuente TEXT,
  certeza TEXT NOT NULL DEFAULT 'canon' CHECK (certeza IN ('canon','leyenda','disputado')),
  estado TEXT NOT NULL DEFAULT 'canon' CHECK (estado IN ('canon','borrador','retirado'))
);

CREATE TABLE IF NOT EXISTS evento (
  entidad_id TEXT PRIMARY KEY REFERENCES entidad(id),
  anio_inicio INTEGER NOT NULL,
  anio_fin INTEGER,
  lugar_id TEXT REFERENCES entidad(id),
  escala TEXT CHECK (escala IN ('local','regional','mundial','cosmica')),
  acciones TEXT NOT NULL DEFAULT '[]'    -- JSON: lo que hace cada actor (para evaluar leyes)
);

CREATE TABLE IF NOT EXISTS evento_participante (
  evento_id TEXT REFERENCES entidad(id),
  entidad_id TEXT REFERENCES entidad(id),
  rol TEXT NOT NULL DEFAULT 'participante',
  PRIMARY KEY (evento_id, entidad_id, rol)
);

CREATE TABLE IF NOT EXISTS causalidad (
  causa_id TEXT REFERENCES entidad(id),
  efecto_id TEXT REFERENCES entidad(id),
  descripcion TEXT,
  PRIMARY KEY (causa_id, efecto_id)
);

CREATE TABLE IF NOT EXISTS ley (
  id TEXT PRIMARY KEY,
  sistema_id TEXT REFERENCES entidad(id),
  dominio TEXT NOT NULL,
  tipo TEXT CHECK (tipo IN ('costo','limite','prohibicion','fuente','requisito','invariante')),
  descripcion TEXT NOT NULL,
  expresion TEXT NOT NULL,              -- JSON Logic evaluable por tools/leyes.py
  alcance TEXT                          -- JSON: {regiones, desde, hasta, tipos_actor}; NULL = universal
);

CREATE TABLE IF NOT EXISTS calendario (
  id TEXT PRIMARY KEY,
  nombre TEXT NOT NULL,
  definicion TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS registro (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL DEFAULT (datetime('now')),
  rama TEXT NOT NULL,
  operacion TEXT NOT NULL,
  objetivo TEXT NOT NULL,
  antes TEXT,
  despues TEXT,
  motivo TEXT,
  propuesto_por TEXT,
  aprobado_por TEXT,
  snapshot_previo TEXT
);

CREATE INDEX IF NOT EXISTS idx_hecho_sujeto ON hecho(sujeto_id, predicado);
CREATE INDEX IF NOT EXISTS idx_hecho_objeto ON hecho(objeto_id);
CREATE INDEX IF NOT EXISTS idx_hecho_vigencia ON hecho(valido_desde, valido_hasta);
CREATE INDEX IF NOT EXISTS idx_entidad_tipo ON entidad(tipo);
