# Plan de calidad

**Proyecto:** Sistema IoT inteligente para el monitoreo y mantenimiento predictivo de motores eléctricos
**Equipo:** Yulieth Tatiana Rengifo (gerente, hardware y firmware) · Juan José Valencia (backend, dashboard e integración) · Pedro José López (IA y pruebas)

Se controlan cuatro atributos: los que el jefe de mantenimiento notaría de inmediato si faltaran y los que ya comprometen el acta (HU-01 a HU-08) y los riesgos R02, R03 y R04.

| Atributo | Estándar (umbral medible) | Cómo se verifica | Quién y cuándo | Si falla |
| --- | --- | --- | --- | --- |
| **Exactitud de las mediciones** | Error máximo frente a un instrumento de referencia: temperatura ±2 °C, corriente ±5 %, RPM ±2 %. Vibración: frecuencia dominante ±5 % respecto a la medida de referencia. | Comparar 10 lecturas por variable contra termómetro, multímetro y tacómetro del laboratorio, y registrar la desviación. | Tatiana Rengifo, al cerrar el paquete 1.3 y antes del Hito 2 (semanas 6-7). | No se avanza a MQTT con esa variable. Se recalibra; si tras dos intentos persiste, se cambia el sensor con el stock de respaldo (R01). |
| **Precisión del modelo de IA** | Accuracy ≥ 88 % en un conjunto de prueba separado desde el inicio (sin fuga de datos) y tasa de falsas alarmas menor que la de un umbral fijo. | Matriz de confusión y métricas por clase (desbalance, sobrecalentamiento, sobrecarga, rodamiento) sobre el conjunto de prueba. | Pedro José López, al cerrar 3.2 y 3.3, antes del Hito 3 (semanas 10-11). | Se amplía el dataset (datos públicos y *data augmentation*) y se reentrena; máximo dos iteraciones. Si sigue por debajo de 88 %, se actualiza R04 y se decide con los docentes si se ajusta el alcance. |
| **Tiempo de respuesta** | Telemetría hasta el dashboard en menos de 2 s; alerta local (buzzer y LED) en menos de 2 s; notificación remota en menos de 10 s. Al menos 95 % de las mediciones cumple. | Medición con 50 eventos reales, comparando marca temporal de envío y de visualización; alerta local con cronómetro, también sin Wi-Fi. | Juan José Valencia, al cerrar 2.1 y de nuevo en 5.2, antes del Hito 4 (semanas 13-14). | Se registra como riesgo y se optimiza (frecuencia de envío, tamaño del mensaje, QoS). No se declara cerrado el hito hasta repetir la medición. |
| **Corrección funcional y revisión entre pares** | Cada historia de usuario (HU-01 a HU-08) cumple todos sus criterios de aceptación, incluido el búfer local de 30 min sin pérdida de eventos. Ningún cambio se mezcla sin revisión. | Lista de verificación por historia de usuario en la prueba de extremo a extremo; aprobación del Pull Request. | Quien programa, antes de abrir el Pull Request; otro integrante revisa antes de mezclar; Pedro José consolida el resultado en 5.2. | El cambio no se mezcla hasta corregirse. Un criterio incumplido pasa a 5.3 (corrección de errores) y se repite la prueba antes del Hito 5. |

**Regla transversal de seguridad:** ninguna prueba con partes giratorias se hace sin protección ni sin supervisión del laboratorista. Si no se cumple, la prueba se suspende ese mismo día.

**Seguimiento:** Yulieth Tatiana Rengifo revisa el estado de estos cuatro atributos en la reunión semanal y antes de cada hito. Cualquier incumplimiento se registra en el plan de riesgos.

**Pendiente de validar con los docentes:** las tolerancias de calibración son una propuesta, pues el Plan de riesgos (sección 9) indica que aún deben confirmarse antes de las pruebas.
