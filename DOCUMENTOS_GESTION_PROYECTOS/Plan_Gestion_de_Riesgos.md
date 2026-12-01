# Plan de gestión de riesgos

## Proyecto: Sistema IoT inteligente para el monitoreo y mantenimiento predictivo de motores eléctricos


------------------------------------------------------------------------

## 1. Propósito y alcance

Este documento identifica, analiza, cuantifica y establece respuestas
para los riesgos que podrían afectar el desarrollo del prototipo IoT
para monitoreo y mantenimiento predictivo de motores eléctricos.

El análisis se realizó recorriendo los paquetes de trabajo de la EDT y
convirtiendo en riesgos los supuestos y dependencias del proyecto. Se
consideran las seis entregas de la EDT:

1.  Hardware y adquisición de datos.
2.  Comunicación IoT y almacenamiento.
3.  Modelo de inteligencia artificial.
4.  Dashboard y alertas.
5.  Integración, pruebas y validación.
6.  Gestión y documentación.

El proyecto contempla un prototipo probado con un motor de baja potencia
en laboratorio, la medición de temperatura, vibración, corriente y
velocidad (RPM), la transmisión y almacenamiento de telemetría, la
detección de anomalías mediante IA y una meta de precisión global igual
o superior al 88 %.

## 2. Criterios de análisis

### 2.1 Escala de probabilidad

    Valor Nivel      Criterio orientativo
  ------- ---------- -----------------------------------------------------
        1 Muy baja   10 %: poco probable durante el proyecto
        2 Baja       30 %: podría ocurrir, pero no es lo habitual
        3 Media      50 %: posibilidad real de ocurrencia
        4 Alta       70 %: es probable que ocurra
        5 Muy alta   90 %: se espera que ocurra o existen señales claras

Los porcentajes son equivalencias de trabajo para calcular el valor
monetario esperado; deben actualizarse si el equipo obtiene datos más
precisos.

### 2.2 Escala de impacto

El impacto se califica de 1 a 5 según el efecto sobre el trabajo, los
entregables, la seguridad o la fecha de cierre. Las horas son una
estimación de esfuerzo adicional del equipo, no horas de calendario.

  ---------------------------------------------------------------------
                     Valor Nivel                     Retrabajo / demora
                                                               estimada
  ------------------------ ------------------- ------------------------
                         1 Muy bajo                       Hasta 2 horas

                         2 Bajo                              3--6 horas

                         3 Moderado                         7--12 horas

                         4 Alto                            13--24 horas

                         5 Muy alto                   Más de 24 horas o
                                                    amenaza un criterio
                                                 esencial de aceptación
  ---------------------------------------------------------------------

Cuando el riesgo afecta la seguridad, el cumplimiento de la meta de IA o
un entregable esencial, el impacto puede ser alto aunque las horas no
representen por sí solas toda la consecuencia.

### 2.3 Severidad y zonas de la matriz

**Severidad = Probabilidad × Impacto.**

  ---------------------------------------------------------------------
                    Severidad Zona                 Tratamiento
  --------------------------- -------------------- --------------------
                       15--25 Roja                 Respuesta
                                                   prioritaria;
                                                   cuantificación
                                                   económica y plan
                                                   completo obligatorio

                        8--14 Ámbar                Seguimiento y
                                                   disparador
                                                   observable; definir
                                                   respuesta si aumenta

                         1--7 Verde                Aceptar y revisar
                                                   durante el
                                                   seguimiento
  ---------------------------------------------------------------------

### 2.4 Supuesto económico para cuantificar

El acta no especifica el presupuesto total ni tarifas internas del
equipo. Para comparar los riesgos se utiliza un **valor de referencia de
\$20.000 COP por hora-equipo**, únicamente como aproximación del costo
del esfuerzo de retrabajo. Cuando corresponde, se agrega un costo
directo estimado de reposición o adquisición de componentes.

Por tanto, los valores económicos de este documento son **estimaciones
preliminares para la actividad académica**, no cotizaciones ni
compromisos de gasto. El equipo debe reemplazarlos por cotizaciones,
presupuesto real y costos acordados si dispone de esa información.

Para el cálculo se utiliza:

-   **Costo del evento:** horas adicionales × \$20.000 COP + costos
    directos estimados.
-   **Costo esperado sin mitigación:** probabilidad inicial × costo del
    evento.
-   **Costo esperado con mitigación:** costo de la acción preventiva +
    probabilidad residual × costo del evento.

------------------------------------------------------------------------

## 3. Identificación de riesgos

Se identificaron 16 riesgos, recorriendo los paquetes de la EDT y
revisando los supuestos del acta. Se incluyen riesgos técnicos, de
personas, requisitos, externos y de proceso.

### 3.1 Registro de riesgos: enunciado de tres partes

Cada enunciado utiliza la estructura **debido a (causa), podría ocurrir
(evento incierto), lo que provocaría (efecto)**.

  -----------------------------------------------------------------------
  ID               EDT relacionada  Categoría        Enunciado del riesgo
  ---------------- ---------------- ---------------- --------------------
  R01              1.1, 1.2         Técnico          Debido a que los
                                                     sensores, el
                                                     microcontrolador y
                                                     los componentes de
                                                     alimentación deben
                                                     ser compatibles
                                                     eléctrica y
                                                     físicamente, podría
                                                     ocurrir que un
                                                     componente
                                                     seleccionado no
                                                     funcione
                                                     correctamente con el
                                                     circuito, lo que
                                                     provocaría compras
                                                     adicionales, cambios
                                                     en el montaje y
                                                     retrasos en la
                                                     adquisición de
                                                     datos.

  R02              1.3              Técnico          Debido a que las
                                                     cuatro variables
                                                     requieren
                                                     calibración y
                                                     comparación con una
                                                     referencia
                                                     apropiada, podría
                                                     ocurrir que las
                                                     lecturas presenten
                                                     ruido, desviaciones
                                                     o valores
                                                     inestables, lo que
                                                     provocaría
                                                     mediciones poco
                                                     confiables y
                                                     retrabajo en el
                                                     hardware y el
                                                     procesamiento.

  R03              3.1              Técnico          Debido a que el
                                                     entrenamiento
                                                     requiere datos
                                                     suficientes,
                                                     representativos y
                                                     etiquetados de
                                                     condiciones normales
                                                     y anómalas, podría
                                                     ocurrir que el
                                                     conjunto de datos
                                                     disponible sea
                                                     insuficiente o esté
                                                     desbalanceado, lo
                                                     que provocaría
                                                     dificultades para
                                                     entrenar y validar
                                                     el modelo de IA.

  R04              3.2, 3.3         Técnico          Debido a que la meta
                                                     del proyecto exige
                                                     una precisión global
                                                     igual o superior al
                                                     88 % y el resultado
                                                     depende de la
                                                     calidad y
                                                     representatividad de
                                                     los datos, podría
                                                     ocurrir que el
                                                     modelo no alcance
                                                     esa meta en el
                                                     conjunto de prueba,
                                                     lo que provocaría
                                                     incumplimiento de un
                                                     criterio de
                                                     aceptación y
                                                     necesidad de ajustar
                                                     el modelo o el
                                                     alcance demostrable.

  R05              2.1, 2.2, 5.1    Técnico          Debido a que el
                                                     dispositivo, el
                                                     servicio receptor y
                                                     el backend deben
                                                     compartir un formato
                                                     y protocolo de
                                                     comunicación
                                                     compatibles, podría
                                                     ocurrir que los
                                                     mensajes MQTT/HTTP
                                                     lleguen incompletos
                                                     o con estructuras
                                                     diferentes, lo que
                                                     provocaría fallos en
                                                     la recepción y en la
                                                     integración de los
                                                     componentes.

  R06              2.1, 2.2, 2.3    Externo          Debido a que la
                                                     transmisión y
                                                     sincronización de
                                                     telemetría dependen
                                                     de la disponibilidad
                                                     y estabilidad de la
                                                     red Wi-Fi, podría
                                                     ocurrir que se
                                                     presenten
                                                     interrupciones o
                                                     latencia elevada
                                                     durante las pruebas,
                                                     lo que provocaría
                                                     pérdida temporal de
                                                     conexión y datos
                                                     desactualizados en
                                                     el dashboard.

  R07              2.3, 4.2         Técnico          Debido a que el
                                                     historial depende de
                                                     una estructura de
                                                     base de datos
                                                     consistente y de
                                                     operaciones
                                                     correctas de
                                                     escritura y
                                                     consulta, podría
                                                     ocurrir que el
                                                     esquema o la
                                                     persistencia
                                                     presenten errores,
                                                     lo que provocaría
                                                     pérdida, duplicación
                                                     o consulta
                                                     incorrecta de
                                                     registros.

  R08              4.1, 4.2, 4.3,   Requisitos       Debido a que algunas
                   4.4                               necesidades del
                                                     usuario final
                                                     todavía deben
                                                     confirmarse mediante
                                                     entrevista y
                                                     validación, podría
                                                     ocurrir que se
                                                     soliciten cambios en
                                                     las variables
                                                     visibles, filtros,
                                                     alertas o indicador
                                                     de salud después de
                                                     desarrollar la
                                                     interfaz, lo que
                                                     provocaría
                                                     modificaciones de
                                                     diseño y retrabajo
                                                     del dashboard.

  R09              4.1, 4.2, 5.3    Personas         Debido a que la
                                                     validación de
                                                     utilidad depende de
                                                     la participación del
                                                     jefe de
                                                     mantenimiento u otro
                                                     usuario
                                                     representativo,
                                                     podría ocurrir que
                                                     el usuario no esté
                                                     disponible en las
                                                     fechas previstas, lo
                                                     que provocaría
                                                     demoras en la
                                                     retroalimentación y
                                                     validación de la
                                                     interfaz y las
                                                     alertas.

  R10              Todos;           Personas         Debido a que el
                   especialmente 1,                  proyecto distribuye
                   2, 3, 4 y 5                       actividades
                                                     especializadas entre
                                                     pocos integrantes
                                                     que también tienen
                                                     compromisos
                                                     académicos, podría
                                                     ocurrir que un
                                                     integrante no
                                                     disponga del tiempo
                                                     previsto o se
                                                     retrase en una tarea
                                                     crítica, lo que
                                                     provocaría bloqueos
                                                     de actividades
                                                     dependientes y
                                                     retrasos en la
                                                     integración.

  R11              1.1, 1.2         Externo          Debido a que el
                                                     proyecto depende de
                                                     la disponibilidad de
                                                     sensores,
                                                     microcontroladores y
                                                     otros componentes de
                                                     proveedores, podría
                                                     ocurrir que un
                                                     componente no esté
                                                     disponible o llegue
                                                     después de lo
                                                     previsto, lo que
                                                     provocaría
                                                     aplazamiento del
                                                     montaje y de las
                                                     pruebas de
                                                     adquisición.

  R12              1.4, 5.1, 5.2    Proceso          Debido a que las
                                                     pruebas del motor y
                                                     del circuito deben
                                                     realizarse en un
                                                     laboratorio y bajo
                                                     condiciones de
                                                     seguridad, podría
                                                     ocurrir que no se
                                                     consiga reservar
                                                     oportunamente el
                                                     espacio o los
                                                     equipos necesarios,
                                                     lo que provocaría
                                                     reprogramación de
                                                     las pruebas y
                                                     retraso en la
                                                     validación.

  R13              1.2, 1.4, 5.2    Externo          Debido a que el
                                                     prototipo se
                                                     conectará a un motor
                                                     y a circuitos
                                                     eléctricos durante
                                                     las pruebas, podría
                                                     ocurrir un
                                                     cortocircuito,
                                                     sobrecalentamiento o
                                                     manipulación
                                                     insegura, lo que
                                                     provocaría daños en
                                                     componentes,
                                                     suspensión de
                                                     pruebas o lesiones.

  R14              4.3              Externo          Debido a que las
                                                     notificaciones
                                                     remotas dependen de
                                                     un servicio o
                                                     proveedor externo y
                                                     de su conectividad,
                                                     podría ocurrir que
                                                     dicho servicio no
                                                     esté disponible
                                                     durante una prueba,
                                                     lo que provocaría
                                                     que el usuario no
                                                     reciba oportunamente
                                                     la notificación
                                                     remota, aunque el
                                                     evento pueda quedar
                                                     registrado.

  R15              4.1, 4.4, 5.3    Requisitos       Debido a que el
                                                     dashboard debe ser
                                                     comprensible para
                                                     usuarios con
                                                     distintos niveles de
                                                     conocimiento
                                                     técnico, podría
                                                     ocurrir que la
                                                     presentación de
                                                     estados, unidades o
                                                     alertas no sea
                                                     suficientemente
                                                     clara para el
                                                     usuario, lo que
                                                     provocaría confusión
                                                     al interpretar el
                                                     estado del motor y
                                                     necesidad de ajustes
                                                     de interfaz.

  R16              6.1, 6.2, 6.3    Proceso          Debido a que la
                                                     documentación, los
                                                     manuales y el
                                                     repositorio se
                                                     elaboran en paralelo
                                                     con el desarrollo,
                                                     podría ocurrir que
                                                     se dejen para el
                                                     cierre o no se
                                                     actualicen con los
                                                     cambios realizados,
                                                     lo que provocaría
                                                     entregables
                                                     incompletos y
                                                     dificultades para
                                                     reproducir o
                                                     sustentar el
                                                     prototipo.
  -----------------------------------------------------------------------

### 3.2 Supuestos convertidos en riesgos

  ---------------------------------------------------------------------
  Supuesto del proyecto              Riesgos relacionados
  ---------------------------------- ----------------------------------
  Los sensores y el microcontrolador R01, R11
  seleccionados serán compatibles y  
  estarán disponibles.               

  Las lecturas de las cuatro         R02
  variables podrán calibrarse con    
  referencias adecuadas.             

  Se conseguirán datos suficientes y R03, R04
  representativos para entrenar y    
  evaluar la IA.                     

  El dispositivo y el backend podrán R05
  intercambiar datos con un          
  protocolo y formato compatibles.   

  Habrá conectividad suficiente para R06
  transmitir y sincronizar datos     
  durante las pruebas.               

  La base de datos permitirá         R07
  almacenar y consultar el historial 
  de manera confiable.               

  Los requisitos del usuario podrán  R08, R15
  confirmarse antes de cerrar el     
  desarrollo de la interfaz.         

  El usuario principal podrá         R09
  participar en la entrevista y      
  validación.                        

  Los integrantes tendrán            R10
  disponibilidad para completar sus  
  tareas y dependencias.             

  El laboratorio y los equipos       R12, R13
  estarán disponibles y se podrán    
  realizar pruebas seguras.          

  El servicio de notificaciones      R14
  remotas estará disponible cuando   
  se pruebe.                         

  El equipo mantendrá actualizados   R16
  los documentos y el repositorio    
  durante el proyecto.               
  ---------------------------------------------------------------------

------------------------------------------------------------------------

## 4. Análisis cualitativo y matriz de riesgos

### 4.1 Evaluación individual

  -------------------------------------------------------------------------
  ID          Probabilidad      Impacto    Severidad      Impacto Zona
                    (1--5)       (1--5)          P×I     estimado 
  --------- -------------- ------------ ------------ ------------ ---------
  R01                    4            4           16         24 h Roja

  R02                    4            4           16         20 h Roja

  R03                    5            5           25         40 h Roja

  R04                    4            5           20         32 h Roja

  R05                    3            4           12         16 h Ámbar

  R06                    3            3            9         10 h Ámbar

  R07                    3            4           12         16 h Ámbar

  R08                    3            4           12         14 h Ámbar

  R09                    4            3           12         12 h Ámbar

  R10                    3            4           12         16 h Ámbar

  R11                    3            4           12         16 h Ámbar

  R12                    3            3            9          8 h Ámbar

  R13                    2            5           10  24 h o más; Ámbar
                                                          además, 
                                                        riesgo de 
                                                        seguridad 

  R14                    2            3            6          6 h Verde

  R15                    2            3            6          8 h Verde

  R16                    2            2            4          4 h Verde
  -------------------------------------------------------------------------

### 4.2 Matriz de probabilidad e impacto

La matriz muestra la severidad de cada riesgo en la intersección de su
probabilidad e impacto.

  --------------------------------------------------------------------------
  Probabilidad   1           2           3           4           5
   Impacto                                                       
  -------------- ----------- ----------- ----------- ----------- -----------
  **5 -- Muy                                                     **R03 (25)
  alta**                                                         🔴**

  **4 -- Alta**                                      **R01 (16), **R04 (20)
                                                     R02 (16)    🔴**
                                                     🔴**        

  **3 -- Media**                         **R06 (9)   **R05 (12), 
                                         🟠**        R07 (12),   
                                                     R08 (12),   
                                                     R10 (12),   
                                                     R11 (12)    
                                                     🟠**        

  **2 -- Baja**              **R16 (4)   **R14 (6),              **R13 (10)
                             🟢**        R15 (6)                 🟠**
                                         🟢**                    

  **1 -- Muy                                                     
  baja**                                                         
  --------------------------------------------------------------------------

**Resumen:** 4 riesgos rojos, 9 riesgos ámbar y 3 riesgos verdes.

> La clasificación es una valoración inicial del equipo. Debe revisarse
> en cada reunión de seguimiento y actualizarse cuando cambie la
> probabilidad, el impacto o la información disponible.

------------------------------------------------------------------------

## 5. Cuantificación económica de los riesgos rojos

Se cuantifican los cuatro riesgos de zona roja. Las probabilidades
porcentuales corresponden a la escala definida anteriormente: P4 = 70 %
y P5 = 90 %. El costo del evento incluye el esfuerzo estimado de
retrabajo y, cuando aplica, costos directos aproximados.

### 5.1 Costos estimados por evento

  -------------------------------------------------------------------------------
  ID       Riesgo                   Horas    Costo de       Costo       Costo del
                                estimadas    esfuerzo     directo          evento
                                                         estimado 
  -------- ------------------ ----------- ----------- ----------- ---------------
  R01      Incompatibilidad          24 h   \$480.000   \$180.000   **\$660.000**
           de componentes                                         

  R02      Lecturas                  20 h   \$400.000   \$100.000   **\$500.000**
           inestables o mala                                      
           calibración                                            

  R03      Datos                     40 h   \$800.000   \$100.000   **\$900.000**
           insuficientes o                                        
           poco                                                   
           representativos                                        

  R04      Modelo por debajo         32 h   \$640.000         \$0   **\$640.000**
           del 88 % de                                            
           precisión                                              
  -------------------------------------------------------------------------------

### 5.2 Comparación con y sin mitigación

**R01 -- Incompatibilidad de componentes**

-   Sin mitigación: 70 % × \$660.000 = **\$462.000 COP** de costo
    esperado.
-   Mitigación propuesta: revisar las hojas de datos y compatibilidad
    eléctrica antes de comprar y realizar una prueba de conexión de los
    componentes críticos.
-   Costo estimado de mitigación: **\$120.000 COP** (6 horas de revisión
    y prueba).
-   Con mitigación: probabilidad residual estimada del 30 % × \$660.000
    = \$198.000; más \$120.000 de mitigación = **\$318.000 COP**.
-   Decisión: mitigar. El costo esperado total disminuye en **\$144.000
    COP**.

**R02 -- Lecturas inestables o mala calibración**

-   Sin mitigación: 70 % × \$500.000 = **\$350.000 COP** de costo
    esperado.
-   Mitigación propuesta: probar cada sensor por separado, comparar sus
    lecturas con una referencia y documentar desviaciones antes de
    integrar.
-   Costo estimado de mitigación: **\$80.000 COP** (4 horas de pruebas).
-   Con mitigación: probabilidad residual estimada del 30 % × \$500.000
    = \$150.000; más \$80.000 de mitigación = **\$230.000 COP**.
-   Decisión: mitigar. El costo esperado total disminuye en **\$120.000
    COP**.

**R03 -- Datos insuficientes o poco representativos**

-   Sin mitigación: 90 % × \$900.000 = **\$810.000 COP** de costo
    esperado.
-   Mitigación propuesta: realizar desde el inicio un inventario de
    fuentes de datos, verificar etiquetas y clases, y preparar un
    conjunto mínimo de datos antes de iniciar el entrenamiento
    definitivo.
-   Costo estimado de mitigación: **\$120.000 COP** (6 horas de
    búsqueda, revisión y preparación inicial).
-   Con mitigación: probabilidad residual estimada del 50 % × \$900.000
    = \$450.000; más \$120.000 de mitigación = **\$570.000 COP**.
-   Decisión: mitigar. El costo esperado total disminuye en **\$240.000
    COP**.

**R04 -- Modelo por debajo del 88 % de precisión**

-   Sin mitigación: 70 % × \$640.000 = **\$448.000 COP** de costo
    esperado.
-   Mitigación propuesta: establecer una línea base temprana, separar
    correctamente entrenamiento y prueba, evaluar métricas y reservar
    iteraciones para ajustar el modelo.
-   Costo estimado de mitigación: **\$100.000 COP** (5 horas de
    evaluación y ajuste preventivo).
-   Con mitigación: probabilidad residual estimada del 30 % × \$640.000
    = \$192.000; más \$100.000 de mitigación = **\$292.000 COP**.
-   Decisión: mitigar. El costo esperado total disminuye en **\$156.000
    COP**.

### 5.3 Resumen de decisión

  -----------------------------------------------------------------------------------------------
  ID             Costo esperado        Costo de  Costo esperado         Total con Ahorro esperado
                 sin mitigación      mitigación        residual        mitigación 
  ----------- ----------------- --------------- --------------- ----------------- ---------------
  R01                 \$462.000       \$120.000       \$198.000     **\$318.000** \$144.000

  R02                 \$350.000        \$80.000       \$150.000     **\$230.000** \$120.000

  R03                 \$810.000       \$120.000       \$450.000     **\$570.000** \$240.000

  R04                 \$448.000       \$100.000       \$192.000     **\$292.000** \$156.000

  **Total**     **\$2.070.000**   **\$420.000**   **\$990.000**   **\$1.410.000** **\$660.000**
  -----------------------------------------------------------------------------------------------

La comparación muestra que las cuatro mitigaciones propuestas reducen el
costo esperado total en aproximadamente **\$660.000 COP**. Por ello, se
recomienda ejecutarlas de forma prioritaria.

------------------------------------------------------------------------

## 6. Plan de respuesta a los riesgos

Los responsables se asignan con base en los roles que aparecen en el
acta, el diccionario de la EDT y la matriz RACI. Para evitar
duplicidades, se utiliza el nombre completo **Yulieth Tatiana Rengifo**
para la gerencia y las responsabilidades de hardware que el documento
también registra como "Tatiana Rengifo".

### 6.1 Riesgos rojos: estrategia, acción, responsable y disparador

  ----------------------------------------------------------------------------
  ID           Estrategia   Acción concreta     Responsable   Disparador
                                                              observable
  ------------ ------------ ------------------- ------------- ----------------
  R01          Mitigar      Antes de comprar,   Yulieth       Una hoja de
                            elaborar una tabla  Tatiana       datos no
                            de compatibilidad   Rengifo y     especifica una
                            de voltaje,         Juan José     característica
                            corriente,          Valencia      necesaria, dos
                            interfaces y                      componentes
                            alimentación de                   presentan
                            cada sensor y                     requisitos
                            microcontrolador.                 eléctricos
                            Probar los                        incompatibles o
                            componentes                       la prueba
                            críticos en una                   inicial no
                            conexión básica y                 reconoce el
                            aprobar la lista de               sensor.
                            materiales.                       

  R02          Mitigar      Probar              Yulieth       Una variable
                            individualmente los Tatiana       presenta
                            cuatro sensores,    Rengifo y     lecturas
                            registrar lecturas  Juan José     inestables,
                            durante una prueba  Valencia      desviación
                            controlada y                      superior a la
                            compararlas con un                tolerancia
                            instrumento o                     acordada o
                            referencia. Ajustar               diferencias
                            el método de                      repetidas frente
                            lectura y                         al instrumento
                            documentar la                     de referencia.
                            desviación antes de               
                            integrar.                         

  R03          Mitigar      Crear un inventario Pedro José    Al iniciar la
                            de fuentes de                     preparación se
                            datos, verificar                  detecta que
                            cantidad y                        faltan registros
                            distribución por                  de una clase,
                            clase, documentar                 hay etiquetas
                            etiquetas y                       dudosas o no
                            preparar un                       existe una
                            conjunto inicial                  fuente
                            validado antes del                suficiente para
                            entrenamiento                     representar las
                            definitivo.                       anomalías
                                                              previstas.

  R04          Mitigar      Entrenar una línea  Pedro José    La primera
                            base temprana,                    evaluación con
                            evaluar el modelo                 datos de prueba
                            con un conjunto de                arroja accuracy
                            prueba separado y                 inferior al 88 %
                            registrar accuracy                o muestra
                            y métricas por                    resultados
                            clase. Si no                      insuficientes en
                            alcanza 88 %,                     una clase
                            comparar                          relevante.
                            alternativas de                   
                            modelo y revisar                  
                            datos y                           
                            características                   
                            antes de la                       
                            validación final.                 
  ----------------------------------------------------------------------------

### 6.2 Riesgos ámbar: seguimiento y disparadores

  -----------------------------------------------------------------------
  ID                Respuesta /       Responsable de    Disparador
                    seguimiento       seguimiento       observable
  ----------------- ----------------- ----------------- -----------------
  R05               Definir y         Juan José         Un mensaje de
                    documentar un     Valencia          prueba llega
                    contrato de                         incompleto, con
                    mensajes (campos,                   nombres de campos
                    unidades,                           diferentes o no
                    identificador y                     puede ser
                    marca temporal)                     interpretado por
                    antes de integrar                   el backend.
                    el dispositivo                      
                    con el backend.                     

  R06               Probar la         Juan José         Se pierde la
                    transmisión en el Valencia          conexión durante
                    lugar de                            una prueba, la
                    laboratorio y                       latencia supera
                    verificar el                        el objetivo de 2
                    comportamiento                      segundos o dejan
                    ante desconexión.                   de llegar
                    Mantener la                         lecturas.
                    alerta local                        
                    independiente de                    
                    Internet y                          
                    comprobar el                        
                    almacenamiento                      
                    temporal                            
                    previsto.                           

  R07               Definir el        Juan José         Una lectura no
                    esquema de datos  Valencia          queda guardada,
                    y probar                            aparece duplicada
                    operaciones de                      o una consulta
                    escritura y                         devuelve valores
                    consulta con                        diferentes de los
                    registros de                        enviados.
                    ejemplo antes de                    
                    cargar el                           
                    historial de                        
                    pruebas.                            

  R08               Confirmar las     Yulieth Tatiana   El Product Owner
                    historias de      Rengifo y Juan    o el usuario
                    usuario y los     José Valencia     solicita un
                    criterios de                        cambio en
                    aceptación con el                   variables,
                    Product Owner y                     filtros, alertas
                    el usuario                          o estados después
                    disponible antes                    de iniciar el
                    de cerrar el                        desarrollo de la
                    diseño de la                        pantalla.
                    interfaz.                           

  R09               Programar la      Yulieth Tatiana   El usuario
                    entrevista o      Rengifo           principal no
                    validación con                      confirma la
                    anticipación y                      reunión o cancela
                    acordar un                          la sesión
                    usuario                             prevista.
                    alternativo, como                   
                    un operario o                       
                    técnico de                          
                    mantenimiento.                      

  R10               Revisar           Yulieth Tatiana   Una tarea crítica
                    semanalmente la   Rengifo           supera su fecha
                    carga y el avance                   acordada o un
                    por responsable;                    integrante
                    redistribuir                        informa que no
                    tareas no                           podrá dedicar el
                    críticas y                          tiempo previsto.
                    documentar                          
                    dependencias para                   
                    evitar bloqueos.                    

  R11               Consultar         Yulieth Tatiana   El proveedor
                    disponibilidad y  Rengifo y Juan    informa que no
                    plazo de entrega  José Valencia     tiene
                    antes de                            existencias,
                    seleccionar                         cambia la fecha
                    definitivamente                     de entrega o el
                    los componentes;                    componente no
                    identificar una                     llega en la fecha
                    alternativa                         acordada.
                    compatible para                     
                    cada componente                     
                    crítico.                            

  R12               Solicitar la      Yulieth Tatiana   No existe
                    reserva del       Rengifo           confirmación de
                    laboratorio y                       reserva o el
                    confirmar con el                    equipo requerido
                    monitor los                         no está
                    equipos, horarios                   disponible en la
                    y condiciones de                    fecha de prueba.
                    uso antes de                        
                    programar las                       
                    pruebas.                            

  R13               Aplicar una lista Yulieth Tatiana   Se detecta
                    de chequeo de     Rengifo y Juan    cableado
                    seguridad,        José Valencia     expuesto,
                    revisar                             calentamiento
                    conexiones y                        anormal, olor a
                    alimentación                        quemado,
                    antes de                            cortocircuito,
                    energizar el                        protección
                    prototipo, y                        inadecuada o
                    realizar pruebas                    ausencia de
                    bajo supervisión                    supervisión
                    del laboratorio.                    requerida.
                                                        Suspender la
                                                        prueba ante
                                                        cualquier señal
                                                        de peligro.
  -----------------------------------------------------------------------

### 6.3 Riesgos verdes: aceptación y revisión

  -----------------------------------------------------------------------
  ID                Estrategia        Responsable de    Disparador
                                      seguimiento       observable
  ----------------- ----------------- ----------------- -----------------
  R14               Aceptar y         Juan José         El servicio
                    registrar el      Valencia          externo devuelve
                    evento localmente                   error o una
                    para que pueda                      notificación de
                    consultarse                         prueba no llega
                    aunque el                           en el tiempo
                    proveedor de                        esperado.
                    notificaciones no                   
                    responda. Revisar                   
                    el servicio                         
                    durante las                         
                    pruebas.                            

  R15               Aceptar           Juan José         El usuario no
                    inicialmente y    Valencia          logra identificar
                    realizar una                        una variable,
                    revisión breve                      interpretar una
                    del dashboard con                   unidad o
                    un usuario;                         reconocer el
                    corregir                            significado de
                    etiquetas o                         una alerta
                    elementos                           durante la
                    confusos si                         prueba.
                    aparecen.                           

  R16               Mantener          Yulieth Tatiana   Un cambio
                    actualizados el   Rengifo, con      integrado no
                    repositorio, los  aportes de todos  aparece en el
                    diagramas y los   los responsables  repositorio, un
                    manuales al                         procedimiento no
                    cerrar cada                         puede repetirse o
                    paquete de                          falta un
                    trabajo, en lugar                   documento de un
                    de concentrar                       entregable al
                    toda la                             revisar el
                    documentación al                    avance.
                    final.                              
  -----------------------------------------------------------------------

------------------------------------------------------------------------

## 7. Reserva de contingencia

La reserva de contingencia se calcula a partir del valor monetario
esperado de los riesgos que se deciden aceptar y que no cuentan con una
mitigación preventiva cuyo costo haya sido incluido en la sección
anterior.

Para los riesgos verdes y ámbar R05--R16 se utiliza la fórmula:

**Costo esperado = Probabilidad de ocurrencia × Costo estimado del
evento.**

Se conserva la escala porcentual definida: P2 = 30 % y P3 = 50 %. Los
costos de evento son aproximaciones basadas en el esfuerzo adicional
estimado a \$20.000 COP por hora-equipo; por eso deben revisarse con el
presupuesto real.

  ID            Probabilidad   Costo del evento estimado        Costo esperado
  ----------- -------------- --------------------------- ---------------------
  R05                   50 %                   \$320.000             \$160.000
  R06                   50 %                   \$200.000             \$100.000
  R07                   50 %                   \$320.000             \$160.000
  R08                   50 %                   \$280.000             \$140.000
  R09                   70 %                   \$240.000             \$168.000
  R10                   50 %                   \$320.000             \$160.000
  R11                   50 %                   \$320.000             \$160.000
  R12                   50 %                   \$160.000              \$80.000
  R13                   30 %                   \$480.000             \$144.000
  R14                   30 %                   \$120.000              \$36.000
  R15                   30 %                   \$160.000              \$48.000
  R16                   30 %                    \$80.000              \$24.000
  **Total**                                                **\$1.380.000 COP**

**Reserva de contingencia preliminar recomendada: \$1.380.000 COP.**

Esta reserva es una estimación académica basada en los riesgos aceptados
de la tabla. No incluye los costos de mitigación de R01--R04, que se
estiman por separado en \$420.000 COP. Si el equipo decide mitigar
alguno de los riesgos ámbar o verdes, debe actualizar la probabilidad
residual y recalcular la reserva para no contar dos veces el mismo
costo.

------------------------------------------------------------------------

## 8. Seguimiento y actualización del registro

La gerente del proyecto, **Yulieth Tatiana Rengifo**, coordinará la
revisión del registro durante las reuniones de seguimiento.

En cada revisión, el equipo deberá:

1.  Verificar si apareció alguno de los disparadores descritos.
2.  Actualizar la probabilidad y el impacto con la evidencia disponible.
3.  Revisar si la severidad cambió de zona.
4.  Comprobar el avance de las acciones de mitigación.
5.  Registrar riesgos nuevos cuando cambien los requisitos, proveedores,
    disponibilidad del equipo o condiciones de laboratorio.
6.  Actualizar los costos esperados y la reserva cuando cambien las
    estimaciones.

Se recomienda revisar los riesgos semanalmente y, adicionalmente, antes
de iniciar el montaje, las pruebas del motor y la integración final.

## 9. Decisiones y validaciones pendientes del equipo

Las siguientes cifras y decisiones son estimaciones de planificación, no
datos expresamente definidos en el acta. El equipo debe validarlas antes
de aprobar formalmente el plan:

-   Confirmar si el valor de referencia de \$20.000 COP por hora-equipo
    es aceptable para el ejercicio o sustituirlo por el criterio
    indicado por el docente.
-   Sustituir los costos directos aproximados de componentes por
    cotizaciones reales cuando estén disponibles.
-   Confirmar las tolerancias de calibración de temperatura, vibración,
    corriente y RPM antes de realizar las pruebas.
-   Definir qué fuentes y clases de datos estarán disponibles para
    entrenar y evaluar el modelo.
-   Confirmar fechas de disponibilidad del laboratorio, equipos y
    usuario de mantenimiento.
-   Revisar que los responsables indicados coincidan con la distribución
    definitiva de tareas del equipo.

------------------------------------------------------------------------

## 10. Conclusión

El registro contiene 16 riesgos identificados a partir de la EDT y los
supuestos del proyecto, cubriendo las cinco categorías exigidas. Los
cuatro riesgos de zona roja corresponden a la compatibilidad de
componentes, la calidad de las mediciones, la disponibilidad y
representatividad de los datos y el cumplimiento de la meta de precisión
del modelo. La comparación económica favorece ejecutar las cuatro
mitigaciones propuestas, con una reducción estimada de \$660.000 COP en
el costo esperado.

Los riesgos ámbar cuentan con disparadores observables y los riesgos
rojos tienen estrategia, acción concreta, responsable y condición de
activación. La reserva de contingencia preliminar para los riesgos
aceptados se estima en **\$1.380.000 COP**, sujeta a la validación de
costos y probabilidades por parte del equipo.
