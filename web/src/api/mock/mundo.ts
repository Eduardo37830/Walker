// SOLO DESARROLLO (VITE_MOCK=1). Mundo de ejemplo «El Mar Partido» para trabajar sin backend.
import type { Calendario, Entidad, Evento, Hallazgo, Hecho, Hueco, JSONSchema, Ley, Predicado } from '../tipos'

export interface DefTipo {
  id: string
  padre: string | null
  descripcion: string
  esquema?: JSONSchema
  temporal?: boolean
  origen: string
}

export interface EntradaHistorial {
  id: number
  ts: string
  operacion: string
  motivo: string | null
  propuesto_por: string | null
  aprobado_por: string | null
  snapshot_previo: string | null
}

export interface EstadoMundo {
  id: string
  nombre: string
  premisa: string | null
  generos: string[]
  tono: string | null
  escala: string | null
  calendario: Calendario | null
  ramas: string[]
  tipos: DefTipo[]
  predicados: Predicado[]
  dominios_ley: string[]
  entidades: Entidad[]
  hechos: Hecho[]
  eventos: Evento[]
  leyes: Ley[]
  hallazgos: Hallazgo[]
  huecos: Hueco[]
  historial: Record<string, EntradaHistorial[]>
}

const obj = (props: Record<string, JSONSchema>): JSONSchema => ({ type: 'object', properties: props })
const str: JSONSchema = { type: 'string' }
const lista: JSONSchema = { type: 'array', items: { type: 'string' } }

export const TIPOS_BASE: DefTipo[] = [
  { id: 'personaje', padre: null, origen: 'base', descripcion: 'Ser con voluntad propia (persona, criatura pensante, deidad, IA…).', esquema: obj({ titulo: str, motivacion: str, rasgos: lista }) },
  { id: 'lugar', padre: null, origen: 'base', descripcion: 'Cualquier sitio en cualquier escala.', esquema: obj({ escala: { type: 'string', enum: ['multiverso', 'plano', 'sistema', 'planeta', 'continente', 'archipielago', 'region', 'ciudad', 'distrito', 'sitio'] }, poblacion: { type: 'integer', minimum: 0 }, clima: str }) },
  { id: 'faccion', padre: null, origen: 'base', descripcion: 'Grupo organizado (reino, gremio, culto, tripulación…).', esquema: obj({ motivacion: str, lema: str }) },
  { id: 'cultura', padre: null, origen: 'base', descripcion: 'Pueblo con costumbres, creencias y economía compartidas.', esquema: obj({ religion: str, costumbres: lista, economia: str }) },
  { id: 'evento', padre: null, origen: 'base', descripcion: 'Suceso fechado con participantes, causas y consecuencias.' },
  { id: 'era', padre: null, origen: 'base', descripcion: 'Periodo histórico con nombre propio.' },
  { id: 'idioma', padre: null, origen: 'base', descripcion: 'Lengua hablada o escrita.', temporal: false },
  { id: 'artefacto', padre: null, origen: 'base', descripcion: 'Objeto o construcción con identidad propia.', esquema: obj({ material: str, poder: str }) },
  { id: 'sistema', padre: null, origen: 'base', descripcion: 'Sistema con leyes propias (una magia, una tecnología…).', temporal: false, esquema: obj({ dominio: str, fuente: str, costo: str }) },
]

export const TIPOS_FANTASIA: DefTipo[] = [
  { id: 'deidad', padre: 'personaje', origen: 'fantasia', descripcion: 'Ser divino con dominios propios.', esquema: obj({ dominios: lista }) },
  { id: 'criatura', padre: null, origen: 'fantasia', descripcion: 'Especie o bestia no humana.', esquema: obj({ habitat: str, peligro: { type: 'integer', minimum: 0, maximum: 10 } }) },
  { id: 'reino', padre: 'faccion', origen: 'fantasia', descripcion: 'Entidad política soberana.' },
  { id: 'orden_magica', padre: 'faccion', origen: 'fantasia', descripcion: 'Grupo que estudia o custodia una magia.' },
  { id: 'reliquia', padre: 'artefacto', origen: 'fantasia', descripcion: 'Objeto de poder mágico o sagrado.' },
  { id: 'magia', padre: 'sistema', origen: 'fantasia', descripcion: 'Sistema mágico con fuente, costo y límites.' },
]

export const TIPOS_MARITIMO: DefTipo[] = [
  { id: 'isla', padre: 'lugar', origen: 'maritimo_aventura', descripcion: 'Isla o islote.', esquema: obj({ mar: str }) },
  { id: 'mar', padre: 'lugar', origen: 'maritimo_aventura', descripcion: 'Mar, estrecho o corriente.' },
  { id: 'barco', padre: 'artefacto', origen: 'maritimo_aventura', descripcion: 'Embarcación.', esquema: obj({ clase: { type: 'string', enum: ['balandra', 'galeon', 'fragata', 'otro'] }, tripulacion_max: { type: 'integer', minimum: 1 } }) },
  { id: 'tripulacion', padre: 'faccion', origen: 'maritimo_aventura', descripcion: 'Tripulación de un barco.' },
  { id: 'fruto_poder', padre: 'artefacto', origen: 'maritimo_aventura', descripcion: 'Fruto o reliquia que concede un poder a cambio de un precio.' },
]

const P = (
  id: string,
  sujeto_tipos: string[],
  objeto_tipos: string[] | null,
  descripcion: string,
  extra: Partial<Predicado> = {},
): Predicado => ({ id, sujeto_tipos, objeto_tipos, cardinalidad: 'n', funcional_en: 'sujeto', simetrico: false, inverso: null, descripcion, ...extra })

export const PREDICADOS: Predicado[] = [
  P('ubicado_en', ['lugar', 'personaje', 'faccion', 'artefacto', 'cultura'], ['lugar'], 'Dónde está algo (un sitio a la vez).', { cardinalidad: '1' }),
  P('miembro_de', ['personaje', 'faccion'], ['faccion', 'cultura'], 'Pertenencia a un grupo.'),
  P('hijo_de', ['personaje'], ['personaje'], 'Filiación.', { inverso: 'padre_de' }),
  P('padre_de', ['personaje'], ['personaje'], 'Progenitor de.', { inverso: 'hijo_de' }),
  P('conyuge_de', ['personaje'], ['personaje'], 'Unión.', { simetrico: true }),
  P('aliado_de', ['personaje', 'faccion', 'cultura'], ['personaje', 'faccion', 'cultura'], 'Alianza.', { simetrico: true }),
  P('enemigo_de', ['personaje', 'faccion', 'cultura'], ['personaje', 'faccion', 'cultura'], 'Enemistad.', { simetrico: true }),
  P('gobierna', ['personaje', 'faccion'], ['lugar', 'faccion'], 'Quién gobierna un lugar o grupo (uno a la vez).', { cardinalidad: '1', funcional_en: 'objeto' }),
  P('lidera', ['personaje'], ['faccion'], 'Liderazgo de un grupo (uno a la vez).', { cardinalidad: '1', funcional_en: 'objeto' }),
  P('pertenece_a_cultura', ['personaje', 'faccion', 'lugar'], ['cultura'], 'Origen cultural.'),
  P('habla', ['personaje', 'cultura'], ['idioma'], 'Lengua que usa.'),
  P('posee', ['personaje', 'faccion'], ['artefacto'], 'Posesión de un objeto.'),
  P('creado_por', ['artefacto', 'sistema', 'lugar', 'faccion'], ['personaje', 'faccion', 'cultura'], 'Autoría.'),
  P('domina', ['personaje', 'faccion', 'cultura'], ['sistema'], 'Sabe usar un sistema.'),
  P('adora', ['personaje', 'faccion', 'cultura'], ['deidad'], 'Culto a una deidad.'),
  P('canaliza', ['personaje', 'reliquia'], ['magia', 'deidad'], 'Fuente de su poder.'),
  P('vinculado_a', ['reliquia', 'personaje', 'lugar'], ['personaje', 'deidad', 'lugar'], 'Vínculo místico.'),
  P('habita', ['criatura'], ['lugar'], 'Dónde vive una criatura.'),
  P('capitan_de', ['personaje'], ['barco', 'tripulacion'], 'Capitanía (una por barco).', { cardinalidad: '1', funcional_en: 'objeto' }),
  P('navega_por', ['barco'], ['mar'], 'Rutas habituales.'),
  P('busca', ['personaje', 'faccion'], ['artefacto', 'lugar', 'personaje'], 'Búsqueda o persecución.'),
]

const E = (
  id: string,
  tipo: string,
  nombre: string,
  nace_en: number | null,
  muere_en: number | null,
  resumen: string,
  atributos: Record<string, unknown> = {},
): Entidad => ({ id, tipo, nombre, resumen, atributos, nace_en, muere_en, estado: 'canon', version: 1 })

const ENTIDADES: Entidad[] = [
  // Lugares
  E('el_mar_partido', 'mar', 'El Mar Partido', -1200, null, 'El mar que la Caída del Cielo Antiguo rajó en dos: aguas tibias al norte, frías y sin fondo al sur.', { escala: 'region', clima: 'templado, con brumas' }),
  E('estrecho_de_las_voces', 'mar', 'Estrecho de las Voces', -1150, null, 'Paso angosto entre Vaelm y Corvessa donde el viento repite nombres de ahogados.', { escala: 'sitio', clima: 'niebla perpetua' }),
  E('vaelm', 'isla', 'Vaelm', -900, null, 'Isla mayor del archipiélago norte, de acantilados blancos y puertos hondos. Sede del Reino de Vaelm.', { escala: 'region', poblacion: 48000, clima: 'templado', mar: 'El Mar Partido' }),
  E('corvessa', 'isla', 'Corvessa', -600, null, 'Isla mercante del sur, rival histórica de Vaelm; allí se alza el Faro de Ysmer.', { escala: 'region', poblacion: 31000, clima: 'seco y ventoso', mar: 'El Mar Partido' }),
  E('islas_ceniza', 'isla', 'Islas de Ceniza', -1100, null, 'Rosario de islotes volcánicos donde nadie vive por voluntad propia.', { escala: 'archipielago', poblacion: 300, clima: 'cálido, lluvia de ceniza', mar: 'El Mar Partido' }),
  E('puerto_alto', 'lugar', 'Puerto Alto', -400, null, 'Capital de Vaelm, escalonada sobre el acantilado; sus campanas marcan las mareas.', { escala: 'ciudad', poblacion: 21000 }),
  E('faro_de_ysmer', 'lugar', 'Faro de Ysmer', -150, null, 'Torre de piedra negra cuya luz no proviene del fuego sino de la Marea Rota.', { escala: 'sitio' }),
  // Personajes
  E('kethrin', 'personaje', 'Kethrin de Vaelm', 280, 340, 'Reina de Vaelm entre el 312 y el 340 TC. Firme, calculadora, llamada «la Reina de las Dos Mareas».', { titulo: 'Reina de Vaelm', motivacion: 'Que Vaelm sobreviva a la caída de los dioses', rasgos: ['calculadora', 'devota', 'implacable con Corvessa'] }),
  E('bram_de_hollin', 'personaje', 'Bram de Hollín', 276, 329, 'Consorte de Kethrin y almirante de la flota real. Murió de fiebre de sal en el 329 TC.', { titulo: 'Almirante', motivacion: 'Proteger a su familia', rasgos: ['leal', 'callado'] }),
  E('aldric', 'personaje', 'Aldric de Vaelm', 318, null, 'Hijo de Kethrin y Bram. Rey de Vaelm desde el 341 TC; firmó la paz con Corvessa.', { titulo: 'Rey de Vaelm', motivacion: 'Terminar la guerra que heredó', rasgos: ['conciliador', 'inseguro'] }),
  E('oren_vasq', 'personaje', 'Oren Vasq', 295, 352, 'Capitán del Albatros Negro, contrabandista y, a ratos, corsario de la corona.', { titulo: 'Capitán', rasgos: ['temerario', 'supersticioso'] }),
  E('lysa_marenne', 'personaje', 'Lysa Marenne', 305, null, 'Gran Farera de la Hermandad del Faro. Ha olvidado su infancia entera a cambio de la Marea Rota.', { titulo: 'Gran Farera', motivacion: 'Mantener encendido el Faro', rasgos: ['serena', 'desmemoriada'] }),
  E('tavi', 'personaje', 'Tavi de las Corrientes', 322, null, 'Grumete del Albatros Negro con un don salvaje para la Marea Rota. El héroe de esta historia.', { titulo: 'Grumete', motivacion: 'Encontrar la Perla del Olvido para recuperar lo que perdió', rasgos: ['impulsivo', 'generoso'] }),
  E('ysmer', 'personaje', 'Ysmer el Constructor', -180, -95, 'Arquitecto de Corvessa que levantó el Faro y fundó la Hermandad.', { titulo: 'Maestro constructor', rasgos: ['visionario'] }),
  E('nerea', 'deidad', 'Nerea', -1200, null, 'Diosa de las mareas. Pactó con los primeros vaelmi y es la fuente de la Marea Rota.', { dominios: ['mareas', 'memoria', 'ahogados'] }),
  E('aurun', 'deidad', 'Aurun', -1200, null, 'Dios de los tres soles, rival de Nerea desde antes de la Caída.', { dominios: ['sol', 'sequía', 'juramentos'] }),
  // Facciones
  E('reino_de_vaelm', 'reino', 'Reino de Vaelm', -420, null, 'Monarquía isleña con sede en Puerto Alto.', { lema: 'La marea vuelve', motivacion: 'Dominar el Estrecho' }),
  E('liga_de_corvessa', 'faccion', 'Liga de Corvessa', -300, null, 'Consejo de casas mercantes que gobierna Corvessa.', { lema: 'Todo tiene precio', motivacion: 'Controlar las rutas de sal' }),
  E('hermandad_del_faro', 'orden_magica', 'Hermandad del Faro', -150, null, 'Orden que custodia el Faro de Ysmer y enseña la Marea Rota a quien acepta olvidar.', { lema: 'Recordamos por quienes olvidan', motivacion: 'Que la luz no se apague' }),
  E('tripulacion_albatros', 'tripulacion', 'Tripulación del Albatros', 318, null, 'Treinta y dos almas, la mitad con recompensa sobre la cabeza.', { motivacion: 'Oro y libertad' }),
  // Artefactos
  E('albatros_negro', 'barco', 'Albatros Negro', 316, null, 'Fragata ligera de velas oscuras, la más rápida del Mar Partido.', { clase: 'fragata', tripulacion_max: 40, material: 'roble de Ceniza' }),
  E('corona_de_espuma', 'reliquia', 'Corona de Espuma', -500, null, 'Corona de nácar que Nerea regaló al primer rey de Vaelm; nunca se seca.', { material: 'nácar', poder: 'Calma las tormentas cercanas' }),
  E('perla_del_olvido', 'fruto_poder', 'Perla del Olvido', -1150, null, 'Perla negra que, según la leyenda, guarda todo lo que la Marea Rota ha cobrado.', { material: 'perla', poder: 'Devuelve recuerdos perdidos' }),
  // Sistemas, culturas, idiomas, criaturas
  E('marea_rota', 'magia', 'Marea Rota', -1150, null, 'Magia de corrientes y tormentas. Quien la usa paga con recuerdos, siempre.', { dominio: 'mareas y clima', fuente: 'Nerea', costo: 'recuerdos propios' }),
  E('vaelmi', 'cultura', 'Los vaelmi', -1150, null, 'Pueblo de pescadores y marinos de Vaelm. Entierran a sus muertos en el mar.', { religion: 'culto a Nerea', costumbres: ['entierro en el mar', 'campanas de marea'], economia: 'pesca y sal' }),
  E('salobre', 'idioma', 'Salobre', -1000, null, 'Lengua de los vaelmi, rica en palabras para el agua y pobre en palabras para el olvido.'),
  E('leviatan_gris', 'criatura', 'Leviatán gris', -1200, null, 'Serpiente marina del Estrecho; sólo emerge cuando Nerea calla.', { habitat: 'aguas profundas del Estrecho', peligro: 9 }),
  E('sirenas_de_bruma', 'criatura', 'Sirenas de bruma', -800, null, 'Cantoras de los islotes de Ceniza que roban nombres.', { habitat: 'Islas de Ceniza', peligro: 6 }),
  // Eras
  E('era_de_las_mareas', 'era', 'Era de las Mareas', -1200, 0, 'Los dioses caminaban sobre el agua y el mar era uno.'),
  E('tras_la_caida', 'era', 'Tras la Caída', 0, null, 'Desde la Caída del Cielo Antiguo: el mar partido, los dioses lejanos.'),
]

const ev = (
  id: string,
  nombre: string,
  tipo: string,
  anio: number,
  escala: Evento['escala'],
  resumen: string,
  lugar_id: string | null,
  participantes: [string, string][] = [],
  causas: string[] = [],
  anio_fin: number | null = null,
): Evento => ({
  id,
  nombre,
  tipo,
  resumen,
  anio_inicio: anio,
  anio_fin,
  fecha: '',
  lugar_id,
  escala,
  participantes: participantes.map(([entidad_id, rol]) => ({ entidad_id, rol })),
  causas,
})

const EVENTOS: Evento[] = [
  ev('pacto_de_las_mareas', 'Pacto de las Mareas', 'pacto', -1150, 'cosmica', 'Nerea concede la Marea Rota a los primeros vaelmi a cambio de su memoria.', 'vaelm', [['nerea', 'otorgante'], ['vaelmi', 'pueblo']]),
  ev('marea_negra', 'La Marea Negra', 'catastrofe', -700, 'mundial', 'Una marea de aceite y ceniza cubre el mar durante tres años.', 'el_mar_partido', [['aurun', 'causante']], ['pacto_de_las_mareas'], -697),
  ev('regalo_de_la_corona', 'El regalo de la Corona', 'rito', -500, 'regional', 'Nerea entrega la Corona de Espuma al primer rey de Vaelm.', 'vaelm', [['nerea', 'otorgante'], ['corona_de_espuma', 'objeto']]),
  ev('fundacion_reino', 'Fundación del Reino de Vaelm', 'fundacion', -420, 'regional', 'Las casas de pescadores se unen bajo una sola corona.', 'puerto_alto', [['reino_de_vaelm', 'fundado']], ['regalo_de_la_corona']),
  ev('despertar_leviatan', 'Despertar del Leviatán', 'catastrofe', -320, 'local', 'El Leviatán gris hunde la flota de sal en el Estrecho.', 'estrecho_de_las_voces', [['leviatan_gris', 'atacante']]),
  ev('construccion_del_faro', 'Construcción del Faro de Ysmer', 'construccion', -150, 'regional', 'Ysmer levanta el Faro y funda la Hermandad para mantenerlo encendido.', 'corvessa', [['ysmer', 'constructor'], ['hermandad_del_faro', 'fundada']], ['despertar_leviatan']),
  ev('guerra_de_la_sal', 'Guerra de la Sal', 'guerra', -60, 'regional', 'Primera guerra abierta entre Vaelm y Corvessa por las salinas.', 'estrecho_de_las_voces', [['reino_de_vaelm', 'beligerante'], ['liga_de_corvessa', 'beligerante']], [], -48),
  ev('caida_del_cielo_antiguo', 'Caída del Cielo Antiguo', 'catastrofe', 0, 'cosmica', 'El cielo se quiebra y parte el mar en dos. Comienza la era Tras la Caída.', 'el_mar_partido', [['nerea', 'testigo'], ['aurun', 'testigo']], ['marea_negra']),
  ev('coronacion_kethrin', 'Coronación de Kethrin', 'coronacion', 312, 'regional', 'Kethrin recibe la Corona de Espuma en Puerto Alto.', 'puerto_alto', [['kethrin', 'coronada'], ['corona_de_espuma', 'objeto']]),
  ev('botadura_albatros', 'Botadura del Albatros Negro', 'botadura', 316, 'local', 'Se bota la fragata de velas oscuras en los astilleros de Ceniza.', 'islas_ceniza', [['albatros_negro', 'botado']]),
  ev('nacimiento_aldric', 'Nacimiento de Aldric', 'nacimiento', 318, 'local', 'Nace el heredero de Kethrin y Bram.', 'puerto_alto', [['aldric', 'nacido'], ['kethrin', 'madre'], ['bram_de_hollin', 'padre']]),
  ev('batalla_del_estrecho', 'Batalla del Estrecho', 'batalla', 325, 'regional', 'La flota de Bram rompe el bloqueo de Corvessa en el Estrecho de las Voces.', 'estrecho_de_las_voces', [['bram_de_hollin', 'almirante'], ['reino_de_vaelm', 'vencedor'], ['liga_de_corvessa', 'vencido']], ['guerra_de_la_sal']),
  ev('muerte_de_bram', 'Muerte de Bram', 'muerte', 329, 'local', 'Bram muere de fiebre de sal.', 'puerto_alto', [['bram_de_hollin', 'fallecido']]),
  ev('caida_primera_luna', 'Caída de la Primera Luna', 'catastrofe', 330, 'mundial', 'La menor de las dos lunas cae al mar del sur; las mareas enloquecen durante un año.', 'el_mar_partido', [['nerea', 'testigo'], ['reino_de_vaelm', 'afectado']]),
  ev('muerte_de_kethrin', 'Muerte de Kethrin', 'muerte', 340, 'regional', 'La reina muere en Puerto Alto; un año de regencia sigue a su muerte.', 'puerto_alto', [['kethrin', 'fallecida']]),
  ev('coronacion_aldric', 'Coronación de Aldric', 'coronacion', 341, 'regional', 'Aldric recibe la Corona de Espuma.', 'puerto_alto', [['aldric', 'coronado'], ['corona_de_espuma', 'objeto']], ['muerte_de_kethrin']),
  ev('viaje_a_ceniza', 'Viaje a las Islas de Ceniza', 'viaje', 344, 'local', 'El Albatros Negro parte en busca de la Perla del Olvido.', 'islas_ceniza', [['oren_vasq', 'capitán'], ['tavi', 'tripulante'], ['albatros_negro', 'barco']]),
  ev('tratado_de_corvessa', 'Tratado de Corvessa', 'tratado', 348, 'regional', 'Aldric y la Liga firman la paz y abren el Estrecho al comercio.', 'corvessa', [['aldric', 'firmante'], ['liga_de_corvessa', 'firmante']], ['batalla_del_estrecho', 'coronacion_aldric']),
]

// Los eventos también son entidades de tipo «evento» (los cita el chat como [E:id]).
const ENTIDADES_EVENTO: Entidad[] = EVENTOS.map((e) =>
  E(e.id, 'evento', e.nombre, e.anio_inicio, e.anio_fin ?? e.anio_inicio, e.resumen),
)

let nh = 0
const H = (
  sujeto_id: string,
  predicado: string,
  objeto_id: string | null,
  valido_desde: number | null = null,
  valido_hasta: number | null = null,
  certeza: Hecho['certeza'] = 'canon',
  valor: string | null = null,
): Hecho => ({
  id: `H-${String(++nh).padStart(4, '0')}`,
  sujeto_id,
  predicado,
  objeto_id,
  valor,
  valido_desde,
  valido_hasta,
  fuente: 'génesis',
  certeza,
})

const HECHOS: Hecho[] = [
  H('vaelm', 'ubicado_en', 'el_mar_partido'), // H-0001
  H('corvessa', 'ubicado_en', 'el_mar_partido'),
  H('islas_ceniza', 'ubicado_en', 'el_mar_partido'),
  H('estrecho_de_las_voces', 'ubicado_en', 'el_mar_partido'),
  H('puerto_alto', 'ubicado_en', 'vaelm', -400), // H-0005
  H('faro_de_ysmer', 'ubicado_en', 'corvessa', -150),
  H('reino_de_vaelm', 'ubicado_en', 'vaelm', -420),
  H('liga_de_corvessa', 'ubicado_en', 'corvessa', -300),
  H('vaelmi', 'adora', 'nerea', -1150),
  H('hermandad_del_faro', 'adora', 'nerea', -150), // H-0010
  H('marea_rota', 'creado_por', 'nerea', -1150),
  H('kethrin', 'gobierna', 'vaelm', 312, 340), // H-0012
  H('aldric', 'gobierna', 'vaelm', 341, null), // H-0013
  H('aldric', 'hijo_de', 'kethrin', 318),
  H('aldric', 'hijo_de', 'bram_de_hollin', 318), // H-0015
  H('kethrin', 'conyuge_de', 'bram_de_hollin', 310, 329),
  H('kethrin', 'lidera', 'reino_de_vaelm', 312, 340),
  H('aldric', 'lidera', 'reino_de_vaelm', 341, null),
  H('kethrin', 'posee', 'corona_de_espuma', 312, 340),
  H('aldric', 'posee', 'corona_de_espuma', 341, null), // H-0020
  H('kethrin', 'pertenece_a_cultura', 'vaelmi', 280),
  H('aldric', 'pertenece_a_cultura', 'vaelmi', 318),
  H('vaelmi', 'habla', 'salobre', -1000),
  H('reino_de_vaelm', 'enemigo_de', 'liga_de_corvessa', -60, 348),
  H('reino_de_vaelm', 'aliado_de', 'liga_de_corvessa', 348, null), // H-0025
  H('faro_de_ysmer', 'creado_por', 'ysmer', -150),
  H('ysmer', 'lidera', 'hermandad_del_faro', -150, -95),
  H('lysa_marenne', 'miembro_de', 'hermandad_del_faro', 322, null),
  H('lysa_marenne', 'lidera', 'hermandad_del_faro', 335, null),
  H('lysa_marenne', 'canaliza', 'marea_rota', 322, null), // H-0030
  H('lysa_marenne', 'canaliza', 'nerea', 335, null),
  H('oren_vasq', 'capitan_de', 'albatros_negro', 318, 352),
  H('oren_vasq', 'capitan_de', 'tripulacion_albatros', 318, 352),
  H('tavi', 'miembro_de', 'tripulacion_albatros', 340, null),
  H('tavi', 'canaliza', 'marea_rota', 339, null), // H-0035
  H('tavi', 'busca', 'perla_del_olvido', 344, null),
  H('liga_de_corvessa', 'busca', 'perla_del_olvido', 330, null, 'leyenda'),
  H('albatros_negro', 'navega_por', 'el_mar_partido', 316, null),
  H('albatros_negro', 'navega_por', 'estrecho_de_las_voces', 344, null),
  H('leviatan_gris', 'habita', 'estrecho_de_las_voces', -1200), // H-0040
  H('sirenas_de_bruma', 'habita', 'islas_ceniza', -800),
  H('aurun', 'enemigo_de', 'nerea', -1200),
  H('corona_de_espuma', 'vinculado_a', 'nerea', -500),
  H('perla_del_olvido', 'vinculado_a', 'nerea', -1150, null, 'leyenda'),
  H('bram_de_hollin', 'miembro_de', 'reino_de_vaelm', 300, 329), // H-0045
  H('oren_vasq', 'aliado_de', 'aldric', 342, null, 'disputado'),
]

const LEYES: Ley[] = [
  { id: 'L-001', sistema_id: 'marea_rota', dominio: 'magia', tipo: 'costo', descripcion: 'Quien usa la Marea Rota paga con recuerdos propios; no hay excepción.', expresion: { '>': [{ var: 'accion.costo.recuerdos' }, 0] }, alcance: null },
  { id: 'L-002', sistema_id: 'marea_rota', dominio: 'magia', tipo: 'limite', descripcion: 'La Marea Rota no puede afectar a deidades.', expresion: { '!': { in: ['deidad', { var: 'objetivo.tipos' }] } }, alcance: null },
  { id: 'L-003', sistema_id: 'marea_rota', dominio: 'divino', tipo: 'fuente', descripcion: 'La Marea Rota mana de Nerea: sin Nerea, la marea se agota.', expresion: { '==': [{ var: 'sistema.fuente' }, 'nerea'] }, alcance: null },
  { id: 'L-004', sistema_id: null, dominio: 'navegacion', tipo: 'prohibicion', descripcion: 'Nadie cruza el Estrecho de las Voces de noche sin luz del Faro.', expresion: { '!': { and: [{ '==': [{ var: 'accion.destino' }, 'estrecho_de_las_voces'] }, { var: 'contexto.noche' }, { '!': { var: 'contexto.faro_encendido' } }] } }, alcance: { regiones: ['estrecho_de_las_voces'] } },
  { id: 'L-005', sistema_id: null, dominio: 'politica', tipo: 'invariante', descripcion: 'Vaelm tiene un solo soberano a la vez.', expresion: { '<=': [{ var: 'soberanos_vigentes' }, 1] }, alcance: { regiones: ['vaelm'] } },
  { id: 'L-006', sistema_id: null, dominio: 'clima', tipo: 'limite', descripcion: 'Las tormentas de bruma no duran más que el mes de Niebla.', expresion: { '<=': [{ var: 'evento.duracion_dias' }, 60] }, alcance: { desde: 0 } },
]

export function crearMarPartido(): EstadoMundo {
  return {
    id: 'mar_partido',
    nombre: 'El Mar Partido',
    premisa: 'Un archipiélago partido en dos por la caída del cielo, donde la única magia cuesta recuerdos y los dioses del mar empiezan a morir.',
    generos: ['fantasia', 'maritimo_aventura'],
    tono: 'melancólico, aventurero',
    escala: 'archipielago',
    calendario: {
      id: 'calendario_mareas',
      nombre: 'Cómputo de las Mareas',
      eras: [
        { nombre: 'Era de las Mareas', abrev: 'EM', inicio_absoluto: -1200, fin_absoluto: 0 },
        { nombre: 'Tras la Caída', abrev: 'TC', inicio_absoluto: 0, fin_absoluto: null },
      ],
      meses: ['Brasa', 'Niebla', 'Sal', 'Ceniza', 'Marea', 'Ocaso'],
      dias_por_mes: 60,
    },
    ramas: ['si_nerea_viviera'],
    tipos: [...TIPOS_BASE, ...TIPOS_FANTASIA, ...TIPOS_MARITIMO],
    predicados: PREDICADOS,
    dominios_ley: ['fisica', 'social', 'politica', 'economia', 'magia', 'divino', 'poder', 'navegacion', 'clima'],
    entidades: [...ENTIDADES, ...ENTIDADES_EVENTO],
    hechos: HECHOS,
    eventos: EVENTOS,
    leyes: LEYES,
    hallazgos: [
      { severidad: 'advertencia', tipo: 'contradiccion', descripcion: 'La Crónica de Puerto Alto (leyenda) sitúa la muerte de Bram en el 331 TC; el canon dice 329 TC.', afecta: ['bram_de_hollin', 'muerte_de_bram'], regla_o_hecho: 'H-0045' },
      { severidad: 'advertencia', tipo: 'anacronismo', descripcion: 'Oren Vasq figura como aliado de Aldric desde el 342 TC, pero la fuente es disputada y Oren tenía recompensa de la corona hasta el 345.', afecta: ['oren_vasq', 'aldric'], regla_o_hecho: 'H-0046' },
    ],
    huecos: [
      { tipo: 'vacio_temporal', descripcion: 'No hay ningún suceso entre el 697 EM y el 500 EM: casi dos siglos en blanco.', afecta: [], desde: -697, hasta: -500 },
      { tipo: 'evento_sin_causa', descripcion: 'La Caída de la Primera Luna no tiene causa registrada.', afecta: ['caida_primera_luna'] },
      { tipo: 'sin_motivacion', descripcion: 'Oren Vasq no tiene motivación declarada.', afecta: ['oren_vasq'] },
      { tipo: 'vacio_temporal', descripcion: 'Vaelm no tiene soberano entre el 340 y el 341 TC (¿regencia?).', afecta: ['vaelm'], desde: 340, hasta: 341 },
    ],
    historial: {},
  }
}
