# Remote Neural Monitoring (RNM) — Notas de investigación

Estado: documento informativo. Se separan las afirmaciones de los métodos establecidos.

## 1. Definición y afirmaciones

«Remote neural monitoring» (RNM, monitorización neural remota) es un término popular y conspirativo que describe una supuesta lectura o monitorización remota de la actividad cerebral, a veces combinada con estimulación remota o «vigilancia del pensamiento». No existe evidencia científica aceptada de lectura remota de pensamientos mediante satélites ni de monitorización neural continua de personas a distancia.

## 2. Neurociencia y tecnologías actuales de monitorización cerebral

Los métodos reales están establecidos, son de laboratorio o clínicos y, en general, requieren equipos próximos a la cabeza o al cuerpo, o sensores implantados:

- **EEG**: actividad eléctrica del cuero cabelludo; buena resolución temporal y resolución espacial limitada; se ve afectada por artefactos y por la atenuación del cráneo.
- **MEG**: campos magnéticos de la actividad neural; buena resolución temporal; requiere instalaciones apantalladas y sensores especializados.
- **fMRI**: señales hemodinámicas (BOLD); buena resolución espacial, pero es indirecta y lenta en relación con la actividad neural; no es un decodificador de pensamientos en tiempo real.
- **PET, imagen óptica y registros intracraneales**: métodos clínicos o de investigación con limitaciones específicas e invasividad cuando se emplean.
- **BCI implantadas**: registran o estimulan mediante electrodos; son invasivas, se usan bajo supervisión clínica y no constituyen monitorización remota encubierta.

Estos métodos no proporcionan un «lector de pensamientos» general y normalmente requieren la participación del sujeto o su proximidad al sensor.

## 3. Monitorización neural real frente a afirmaciones

| Afirmación | Comprobación de la realidad |
|---|---|
| Leer pensamientos a distancia mediante satélites | No existe un método establecido; requiere hardware invasivo o próximo al sujeto, o señales fuertes con límites conocidos |
| Monitorización continua de personas | No está respaldada; los métodos prácticos están limitados por la señal, la resolución, los artefactos y las restricciones éticas y regulatorias |
| Detectar habla o intención a distancia | No está establecido; la percepción del habla es un proceso neural complejo |
| «Lectura mental» a partir del audio | Sin base científica |

## 4. Limitaciones científicas y técnicas

- **Atenuación de la señal y problema inverso**: las señales son débiles, la conducción de volumen y las múltiples fuentes posibles hacen que la reconstrucción esté mal planteada.
- **Compromiso entre resolución y tiempo**: los métodos no invasivos intercambian resolución espacial y temporal; ninguno da acceso sin restricciones al contenido.
- **Artefactos**: movimiento ocular, músculo, interferencia eléctrica y ruido ambiental.
- **Ética y privacidad**: la monitorización plantea cuestiones de consentimiento, privacidad y protección de datos; su uso clínico y de investigación está sujeto a supervisión.
- **Afirmaciones frente a patentes**: las patentes pueden describir mecanismos especulativos; no son prueba de rendimiento.

## 5. Implicaciones para este software

- No implementar «detección de RNM», «identificación de atacantes» ni interceptación neural.
- Si se mencionan datos neurales, describir los métodos de captación establecidos y sus límites.
- Mantener el alcance de la aplicación en generación de audio, reproducción, enmascaramiento, confort y seguridad.
