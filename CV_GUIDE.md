# Guía de CV, Postulación y Entrevista — Laboratorio Lazar (Pasante Análisis de Datos)

Este documento está armado específicamente para tu perfil de **Data Science & AI** aplicado a la búsqueda de **Pasante para análisis de datos (Producción y Manufactura / Programación de producción)** en **Laboratorio Lazar**.

---

## 1. Cómo poner este proyecto en tu CV (Listo para copiar y adaptar)

Ubicación sugerida: sección **Proyectos Destacados** (arriba de experiencia si todavía no tenés experiencia formal en planta).

**Título del proyecto:**
**Torre de Control MRP & Planeamiento Farmacéutico (Python, SQL, Machine Learning, FastAPI)** | *[Link a GitHub]*

**Bullets de alto impacto (formato Acción + Tecnología + Resultado):**
- **Modelado SQL & Explosión MRP GMP:** Diseñé una base relacional en SQLite (9 tablas) y consultas con CTEs y *Window Functions* para calcular explosión de materiales con mermas de fraccionamiento, diferenciando inventario `Liberado/Fraccionado` vs. `Cuarentena de Control de Calidad` y `Bloqueado`.
- **Predicción de Atrasos en Control de Calidad (Scikit-Learn):** Entrené modelos `GradientBoosting` sobre 720 registros históricos de ensayos (`HPLC`, `Microbiología`) logrando **ROC-AUC 0.926** y **MAE de 1.27 días**, priorizando activaciones tempranas de lotes críticos (`VEN`).
- **Forecast Estacional & Coberturas:** Implementé regresión `Ridge` con componentes cíclicos de Fourier (**MAPE 6.29%**) para proyectar demanda mensual, calcular **Días de Cobertura (DOS)**, stock de seguridad dinámico al 95% de nivel de servicio y sugerir órdenes de producción y compra (`>= MOQ`).
- **Capacidad de Planta (Sólidos vs. No Sólidos) & Simulador What-If:** Construí una aplicación web con **FastAPI** que mide utilización semanal de líneas incluyendo tiempos de limpieza GMP (*changeover*), detecta cuellos de botella (`>= 90%`) y simula el impacto de variaciones de demanda o demoras en Calidad.

---

## 2. Mensaje corto para destacar en HiringRoom / LinkedIn

> *"Hola! Estoy cursando la carrera de Data Science e IA y me postulé para la pasantía en Análisis de Datos en Programación de la Producción. Para prepararme específicamente para los desafíos del área (MRP, fraccionamiento, activación con Control de Calidad, coberturas y capacidad de Sólidos y No Sólidos), desarrollé un proyecto end-to-end en Python, SQL y Machine Learning que simula una Torre de Control de Planeamiento Farmacéutico GMP. Les comparto el repositorio por si les resulta de interés para evaluar mi enfoque analítico: [LINK]"*

---

## 3. Cómo defenderlo en la entrevista (Conectando Data Science con Planta)

Si te preguntan **"¿Por qué estudiás Data Science & AI si la búsqueda menciona Ingeniería Industrial o Informática?"**, usá este enfoque:

1. **Hablás el idioma de la planta, no solo el del código:**
   - *"En farma no alcanza con sumar el stock total del ERP: un API en `Cuarentena de Control de Calidad` no puede entrar a `Fraccionamiento`. Por eso separé el inventario por estado GMP en el modelo de datos y en la explosión MRP."*
2. **El Machine Learning resuelve cuellos de botella reales (no es IA por moda):**
   - *"El modelo de Gradient Boosting no reemplaza al analista de planeamiento: le da un **Risk Score** de atraso en Calidad según complejidad del ensayo (`Microbiología + HPLC`), Tier del proveedor y desvíos previos, para saber qué lote activar hoy con CC antes de que quiebre la línea."*
3. **Diferenciás Sólidos y No Sólidos con métricas concretas:**
   - *"En el tablero de capacidad incorporé no solo horas-máquina por lote, sino también las horas de limpieza y cambio de formato GMP entre órdenes, para detectar semanas sobre-cargadas (`>= 90%`) y rankear prioridades según criticidad sanitaria (Vital/Esencial) y cobertura."*
4. **Simulación What-If en tiempo real:**
   - *"En la entrevista podés mostrar el slider de demora extra de Calidad o aumento de demanda y explicar cómo cambian automáticamente las órdenes sugeridas y los SKUs en riesgo."*

---

## 4. Qué podés agregar vos para hacerlo aún más tuyo

- Subilo a tu **GitHub público** con capturas de pantalla de las 4 pestañas en el `README.md`.
- Opcional: desplegalo gratis en **Render** o **Railway** (detectan `uvicorn app.main:app` automáticamente) para poder poner **"Demo en vivo"** en tu CV además del link a GitHub.
- Opcional: agregá un notebook `notebooks/exploratory_analysis.ipynb` si querés mostrar gráficos exploratorios en Python paso a paso.
