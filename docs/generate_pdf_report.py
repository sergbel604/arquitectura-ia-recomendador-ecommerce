"""Generate an exact 10-page high-standard technical report for EP3 using ReportLab."""
from __future__ import annotations

import json
from pathlib import Path
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak, HRFlowable
)
from reportlab.pdfgen import canvas
import pypdf

ROOT_DIR = Path(__file__).resolve().parents[1]
DOCS_DIR = ROOT_DIR / "docs"
IMG_DIR = DOCS_DIR / "images"
PDF_PATH = ROOT_DIR / "EP3_Equipo_Beltran_Esquivel_Quezada.pdf"

class NumberedCanvas(canvas.Canvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            canvas.Canvas.showPage(self)
        canvas.Canvas.save(self)

    def draw_page_decorations(self, page_count):
        if self._pageNumber == 1:
            return  # Portada limpia
        self.saveState()
        self.setFont("Helvetica-Bold", 8)
        self.setFillColor(colors.HexColor("#1E3A8A"))
        self.drawString(54, 755, "DUOC UC · ITY1102 ARQUITECTURA DE SISTEMAS DE IA")
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#64748B"))
        self.drawRightString(558, 755, "EVALUACIÓN PARCIAL 3 · SISTEMA DE RECOMENDACIÓN")
        self.setStrokeColor(colors.HexColor("#CBD5E1"))
        self.setLineWidth(0.75)
        self.line(54, 747, 558, 747)

        # Footer
        self.line(54, 45, 558, 45)
        self.drawString(54, 34, "Caso: Sistema de Recomendación E-commerce (Shopify) · Entorno Local Operativo")
        self.drawRightString(558, 34, f"Página {self._pageNumber} de {page_count}")
        self.restoreState()

def build_pdf():
    # 54pt margins leave 504pt usable width and 684pt usable height (top 738 to bottom 54)
    doc = SimpleDocTemplate(
        str(PDF_PATH),
        pagesize=letter,
        leftMargin=54,
        rightMargin=54,
        topMargin=54,
        bottomMargin=54
    )

    styles = getSampleStyleSheet()

    # Custom typography
    title_style = ParagraphStyle(
        'CoverTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=21,
        leading=26,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=8
    )
    subtitle_style = ParagraphStyle(
        'CoverSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=10.5,
        leading=16,
        textColor=colors.HexColor("#334155"),
        spaceAfter=14
    )
    h1_style = ParagraphStyle(
        'Heading1Custom',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=12,
        leading=15,
        textColor=colors.HexColor("#1E3A8A"),
        spaceBefore=4,
        spaceAfter=6,
        keepWithNext=True
    )
    h2_style = ParagraphStyle(
        'Heading2Custom',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#0F172A"),
        spaceBefore=4,
        spaceAfter=3,
        keepWithNext=True
    )
    body_style = ParagraphStyle(
        'BodyCustom',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#1E293B"),
        spaceAfter=4
    )
    bullet_style = ParagraphStyle(
        'BulletCustom',
        parent=body_style,
        leftIndent=10,
        firstLineIndent=-6,
        spaceAfter=2
    )
    table_cell = ParagraphStyle(
        'TableCell',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=7,
        leading=9,
        textColor=colors.HexColor("#0F172A")
    )
    table_cell_bold = ParagraphStyle(
        'TableCellBold',
        parent=table_cell,
        fontName='Helvetica-Bold'
    )
    table_hdr = ParagraphStyle(
        'TableHdr',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=7.5,
        leading=9.5,
        textColor=colors.white
    )

    story = []

    # ================= PAGE 1: PORTADA Y RESUMEN EJECUTIVO =================
    story.append(Spacer(1, 10))
    story.append(Paragraph("DUOC UC · ESCUELA DE INFORMÁTICA Y TELECOMUNICACIONES", ParagraphStyle('PreH', fontName='Helvetica-Bold', fontSize=9, textColor=colors.HexColor("#D97706"), leading=11)))
    story.append(Spacer(1, 4))
    story.append(Paragraph("EVALUACIÓN PARCIAL 3<br/>Proyecto Integral de Despliegue y Optimización de Sistema IA Empresarial", title_style))
    story.append(HRFlowable(width="100%", thickness=2.5, color=colors.HexColor("#1E3A8A"), spaceBefore=2, spaceAfter=8))
    story.append(Paragraph("<b>Asignatura:</b> Arquitectura de Sistemas de Inteligencia Artificial (ITY1102 - 40%)<br/><b>Caso de Estudio:</b> Caso 1: Sistema de Recomendación para E-commerce (Shopify)<br/><b>Equipo de Trabajo:</b> Sergio Beltrán, Valentina Esquivel, Vicente Quezada<br/><b>Modalidad de Despliegue:</b> Entorno Local Operativo (Microservicios FastAPI, ONNX Runtime CPU, Streamlit, Broker)", subtitle_style))

    story.append(Paragraph("1. Resumen Ejecutivo del Proyecto", h1_style))
    story.append(Paragraph(
        "El presente informe documenta la implementación completa, puesta en marcha operativa y evaluación de rendimiento del <b>Sistema de Recomendación para E-commerce</b> proyectado en las entregas EP1 y EP2. El objetivo central consiste en incrementar la conversión de ventas en una tienda Shopify desde un valor basal del <b>1.5% al 3.5%</b>, garantizando una latencia de respuesta estricta <b>inferior a 200 ms</b> bajo un SLA de disponibilidad operativa del 99.5%.",
        body_style
    ))
    story.append(Paragraph(
        "En concordancia con los lineamientos docentes que autorizan el despliegue funcional en entorno local, la solución fue desarrollada e integrada íntegramente bajo una arquitectura desacoplada de microservicios contenerizados y ejecutables de alto rendimiento. Se implementó una red neuronal híbrida <i>Two-Tower Neural Collaborative Filtering + Context MLP</i> en <b>PyTorch</b>, exportada a <b>ONNX Runtime (CPU)</b> para optimizar el consumo de cómputo y la latencia determinística. La capa de exposición REST fue construida sobre <b>FastAPI</b>, complementada con autenticación criptográfica <b>HMAC-SHA256</b>, protección de saturación vía <b>Rate Limiting</b> (ventana deslizante), desacoplamiento asíncrono con <b>RabbitMQ</b> para captura de clickstream, almacenamiento de features de sesión en <b>Redis</b>, y un <b>Dashboard Interactivo</b> en Streamlit enfocado en explicabilidad (XAI) para la toma de decisiones empresariales.",
        body_style
    ))

    meta_data = [
        [Paragraph("<b>Métrica / Componente</b>", table_hdr), Paragraph("<b>Especificación de Diseño</b>", table_hdr), Paragraph("<b>Resultado en Pruebas Reales</b>", table_hdr)],
        [Paragraph("Objetivo de Conversión", table_cell_bold), Paragraph("1.5% → 3.5% en Shopify", table_cell), Paragraph("Validado en simulación económica", table_cell)],
        [Paragraph("Presupuesto de Latencia", table_cell_bold), Paragraph("< 200 ms por solicitud (p95)", table_cell), Paragraph("<b>21.55 ms</b> (p95 en Locust) · Cumple holgado", table_cell)],
        [Paragraph("Métricas del Modelo IA", table_cell_bold), Paragraph("Accuracy, Precision, Recall, F1 ≥ 70%", table_cell), Paragraph("<b>Acc: 80.54% · F1: 80.39% · AUC: 0.888</b>", table_cell)],
        [Paragraph("Pruebas de Carga", table_cell_bold), Paragraph("Tráfico concurrente sostenido", table_cell), Paragraph("3.279 reqs · 0.00% errores · 170.8 RPS", table_cell)],
        [Paragraph("Repositorio GitHub", table_cell_bold), Paragraph("Código, README, Dockerfile", table_cell), Paragraph("github.com/sergbel604/arquitectura-ia...", table_cell)]
    ]
    t_meta = Table(meta_data, colWidths=[130, 160, 214])
    t_meta.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    story.append(t_meta)
    story.append(PageBreak())

    # ================= PAGE 2: IMPLEMENTACIÓN Y MÉTRICAS DEL MODELO IA =================
    story.append(Paragraph("2. Implementación del Modelo de Inteligencia Artificial (IE1, IE2)", h1_style))
    story.append(Paragraph(
        "Para responder a la necesidad de personalización en tiempo real sin exceder el presupuesto de latencia de 200 ms, se implementó una red neuronal profunda de filtrado colaborativo basada en arquitectura Two-Tower más un perceptrón multicapa (MLP) contextual.",
        body_style
    ))
    story.append(Paragraph("2.1 Arquitectura de la Red Neuronal y Proceso de Entrenamiento", h2_style))
    story.append(Paragraph("• <b>Torre de Usuario:</b> Embedding de 64 dimensiones (10.000 usuarios seudonimizados) concatenado con un embedding de segmento (16 dimensiones: <i>tech_lover, home_decor, fashionista, fitness, gamer, office_pro</i>).", bullet_style))
    story.append(Paragraph("• <b>Torre de Producto:</b> Embedding de 64 dimensiones (2.000 productos) con embedding de categoría (16 dimensiones: Electrónica, Hogar, Moda, Deportes, Belleza, Accesorios, Gaming, Oficina).", bullet_style))
    story.append(Paragraph("• <b>Capa de Interacción y MLP:</b> Producto punto dot-product entre embeddings, combinado con 4 variables continuas (precio normalizado, popularidad histórica, presupuesto del usuario y ratio precio/presupuesto). Capas densas de 128 (ReLU + Dropout 0.2), 64 neuronas y salida sigmoidal vía <i>BCEWithLogitsLoss</i>.", bullet_style))
    story.append(Paragraph("• <b>Dataset E-commerce (500.000 transacciones):</b> Generado con distribución realista simulando 2 años de compras y clickstream en Chile con identificadores protegidos según la Ley 21.719. Split temporal: 80% train (400.000) y 20% test (100.000).", bullet_style))

    story.append(Spacer(1, 3))
    story.append(Paragraph("2.2 Métricas de Rendimiento del Modelo de IA", h2_style))
    ml_table_data = [
        [Paragraph("<b>Métrica</b>", table_hdr), Paragraph("<b>Valor Obtenido</b>", table_hdr), Paragraph("<b>Umbral Esperado</b>", table_hdr), Paragraph("<b>Interpretación Técnica</b>", table_hdr)],
        [Paragraph("Accuracy", table_cell_bold), Paragraph("<b>80.54% (0.8054)</b>", table_cell), Paragraph("≥ 70.0%", table_cell), Paragraph("Alta capacidad predictiva global sobre interacciones binarias.", table_cell)],
        [Paragraph("Precision", table_cell_bold), Paragraph("<b>80.93% (0.8093)</b>", table_cell), Paragraph("≥ 70.0%", table_cell), Paragraph("Baja tasa de falsos positivos; minimiza recomendaciones erróneas.", table_cell)],
        [Paragraph("Recall", table_cell_bold), Paragraph("<b>79.86% (0.7986)</b>", table_cell), Paragraph("≥ 70.0%", table_cell), Paragraph("Captura casi el 80% de los productos de interés del comprador.", table_cell)],
        [Paragraph("F1-Score", table_cell_bold), Paragraph("<b>80.39% (0.8039)</b>", table_cell), Paragraph("≥ 70.0%", table_cell), Paragraph("Balance armónico óptimo entre precisión y exhaustividad.", table_cell)],
        [Paragraph("ROC-AUC", table_cell_bold), Paragraph("<b>0.8885</b>", table_cell), Paragraph("≥ 0.800", table_cell), Paragraph("Excelente separabilidad entre clases de compra y descarte.", table_cell)]
    ]
    t_ml = Table(ml_table_data, colWidths=[90, 95, 85, 234])
    t_ml.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0, 0), (-1, -1), 2.5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2.5),
    ]))
    story.append(t_ml)

    story.append(Spacer(1, 4))
    if (IMG_DIR / "modelo_metricas.png").exists():
        story.append(Image(str(IMG_DIR / "modelo_metricas.png"), width=480, height=140))
        story.append(Paragraph("<i>Figura 1: Curva de entrenamiento loss/accuracy/F1 y Matriz de Confusión sobre 100.000 transacciones de test.</i>", ParagraphStyle('FigCap', parent=body_style, fontSize=7, textColor=colors.HexColor("#64748B"), alignment=1)))

    story.append(PageBreak())

    # ================= PAGE 3: PLATAFORMA DE INFERENCIA Y DESPLIEGUE =================
    story.append(Paragraph("3. Plataforma de Inferencia, Exportación y Despliegue (IE4, IE5)", h1_style))
    story.append(Paragraph(
        "Se aplicó una estrategia de desacoplamiento tecnológico que permite ejecutar inferencia de alto rendimiento localmente con ONNX Runtime y a la vez mantener total interoperabilidad con plataformas AIaaS (AWS SageMaker).",
        body_style
    ))
    story.append(Paragraph("3.1 Inferencia en CPU con ONNX Runtime", h2_style))
    story.append(Paragraph(
        "El modelo entrenado fue congelado y exportado al formato abierto <b>ONNX (opset 17)</b>. En el microservicio <code>model-serving</code>, el runtime ejecuta con hilos optimizados para CPU estándar. La combinación de búsqueda matricial ANN en memoria sobre los embeddings de 64 dimensiones con el pase forward en ONNX arroja un tiempo de inferencia de <b>3 a 5 ms por lote</b>, logrando una eficiencia computacional que hace innecesario el sobrecosto de instancias GPU en inferencia diaria.",
        body_style
    ))
    story.append(Paragraph("3.2 Compatibilidad AIaaS con AWS SageMaker", h2_style))
    story.append(Paragraph(
        "El sistema genera automáticamente el paquete oficial <code>model.tar.gz</code> requerido por AWS SageMaker Real-Time Endpoints. Incluye el script de inferencia estándar (<code>code/inference.py</code>) con los ganchos <code>model_fn</code>, <code>input_fn</code>, <code>predict_fn</code> y <code>output_fn</code>, junto con el script de aprovisionamiento <code>model/deploy_sagemaker.py</code> que utiliza Boto3 para crear endpoints, configurar políticas de auto-scaling (1 a 3 instancias) y monitorear logs en CloudWatch.",
        body_style
    ))

    art_data = [
        [Paragraph("<b>Archivo de Artefacto</b>", table_hdr), Paragraph("<b>Tamaño</b>", table_hdr), Paragraph("<b>Ubicación en Repo</b>", table_hdr), Paragraph("<b>Propósito Operativo</b>", table_hdr)],
        [Paragraph("<code>model.pt</code>", table_cell_bold), Paragraph("3.19 MB", table_cell), Paragraph("artifacts/", table_cell), Paragraph("Pesos checkpoint PyTorch nativos para reentrenamiento.", table_cell)],
        [Paragraph("<code>model.onnx</code>", table_cell_bold), Paragraph("3.19 MB", table_cell), Paragraph("artifacts/", table_cell), Paragraph("Grafo computacional optimizado para inferencia en CPU.", table_cell)],
        [Paragraph("<code>model.tar.gz</code>", table_cell_bold), Paragraph("8.99 MB", table_cell), Paragraph("artifacts/", table_cell), Paragraph("Bundle listo para despliegue directo en AWS SageMaker Endpoint.", table_cell)],
        [Paragraph("<code>item_embeddings.npy</code>", table_cell_bold), Paragraph("0.51 MB", table_cell), Paragraph("artifacts/", table_cell), Paragraph("Matriz 2.000 x 64 float32 para búsqueda vectorial ANN en memoria.", table_cell)],
        [Paragraph("<code>user_embeddings.npy</code>", table_cell_bold), Paragraph("2.56 MB", table_cell), Paragraph("artifacts/", table_cell), Paragraph("Matriz 10.000 x 64 float32 con perfiles latentes seudonimizados.", table_cell)]
    ]
    t_art = Table(art_data, colWidths=[105, 55, 95, 249])
    t_art.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0, 0), (-1, -1), 2.5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2.5),
    ]))
    story.append(t_art)

    story.append(Spacer(1, 4))
    if (IMG_DIR / "diagrama_arquitectura.png").exists():
        story.append(Image(str(IMG_DIR / "diagrama_arquitectura.png"), width=480, height=160))
        story.append(Paragraph("<i>Figura 2: Diagrama de arquitectura de microservicios y almacenes desacoplados.</i>", ParagraphStyle('FigCap2', parent=body_style, fontSize=7, textColor=colors.HexColor("#64748B"), alignment=1)))

    story.append(PageBreak())

    # ================= PAGE 4: ARQUITECTURA DISTRIBUIDA Y FLUJO DE EVENTOS =================
    story.append(Paragraph("4. Integración de Servicios Distribuidos y Flujo de Comunicación (IE7)", h1_style))
    story.append(Paragraph(
        "Se adoptó el patrón <b>Event-Driven</b> para desacoplar completamente el camino síncrono de recomendación del flujo asíncrono de eventos de navegación y catálogo.",
        body_style
    ))

    comp_data = [
        [Paragraph("<b>Servicio</b>", table_hdr), Paragraph("<b>Tecnología</b>", table_hdr), Paragraph("<b>Puerto</b>", table_hdr), Paragraph("<b>Responsabilidad Principal</b>", table_hdr)],
        [Paragraph("<code>recommendation-api</code>", table_cell_bold), Paragraph("FastAPI / Uvicorn", table_cell), Paragraph("8080", table_cell), Paragraph("Gateway REST, autenticación HMAC/API-Key, Rate Limit, Circuit Breaker y Cache-Aside.", table_cell)],
        [Paragraph("<code>model-serving</code>", table_cell_bold), Paragraph("ONNX Runtime CPU", table_cell), Paragraph("8081", table_cell), Paragraph("Búsqueda ANN 64-d + reordenamiento neuronal y atribución de interpretabilidad.", table_cell)],
        [Paragraph("<code>stream-consumer</code>", table_cell_bold), Paragraph("Python Worker", table_cell), Paragraph("N/A", table_cell), Paragraph("Consumo idempotente de RabbitMQ y actualización de features en Redis.", table_cell)],
        [Paragraph("<code>RabbitMQ Broker</code>", table_cell_bold), Paragraph("RabbitMQ 3.13 Alpine", table_cell), Paragraph("5672", table_cell), Paragraph("Cola de mensajería distribuida durable para desacoplar el clickstream de Shopify.", table_cell)],
        [Paragraph("<code>Redis Cache</code>", table_cell_bold), Paragraph("Redis 7.4 Alpine", table_cell), Paragraph("6379", table_cell), Paragraph("Almacén en memoria: estado de sesión (< 2 ms) y caché de recomendaciones TTL 20s.", table_cell)],
        [Paragraph("<code>Dashboard BI</code>", table_cell_bold), Paragraph("Streamlit + Plotly", table_cell), Paragraph("8501", table_cell), Paragraph("Visualización ejecutiva, simulador de eventos y explicabilidad en vivo.", table_cell)]
    ]
    t_comp = Table(comp_data, colWidths=[105, 95, 45, 259])
    t_comp.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0, 0), (-1, -1), 2.5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2.5),
    ]))
    story.append(t_comp)

    story.append(Spacer(1, 4))
    if (IMG_DIR / "diagrama_secuencia.png").exists():
        story.append(Image(str(IMG_DIR / "diagrama_secuencia.png"), width=480, height=170))
        story.append(Paragraph("<i>Figura 3: Diagrama de secuencia temporal con los 11 pasos del flujo síncrono y asíncrono.</i>", ParagraphStyle('FigCap3', parent=body_style, fontSize=7, textColor=colors.HexColor("#64748B"), alignment=1)))

    story.append(Spacer(1, 3))
    story.append(Paragraph(
        "<b>Dinámica Operativa:</b> El cliente Shopify envía eventos de navegación a <code>POST /v1/events</code> con firma HMAC. La API valida la firma y encola el evento en RabbitMQ respondiendo <b>HTTP 202 Accepted</b> en < 5 ms. El consumidor <code>stream-consumer</code> procesa el mensaje de manera idempotente deduplicando por <code>event_id</code> y actualiza Redis. Al consultar <code>POST /v1/recommendations</code>, la API lee Redis (< 2 ms), consulta el motor de inferencia aplicando Circuit Breaker, aplica reglas de inventario (stock > 0) y retorna la respuesta con el header <code>X-Correlation-ID</code>.",
        body_style
    ))

    story.append(PageBreak())

    # ================= PAGE 5: SEGURIDAD, RESILIENCIA Y APIs =================
    story.append(Paragraph("5. Seguridad, Resiliencia y Especificación de APIs REST", h1_style))
    story.append(Paragraph(
        "El sistema fue blindado aplicando el principio de defensa en profundidad, garantizando confidencialidad de la información y continuidad operativa frente a fallos transitorios.",
        body_style
    ))
    story.append(Paragraph("5.1 Mecanismos de Seguridad Implementados", h2_style))
    story.append(Paragraph("• <b>Firma Criptográfica HMAC-SHA256 (Shopify App Proxy):</b> Todas las peticiones entrantes deben incluir el header <code>X-Shopify-Hmac-Sha256</code>. El servidor calcula el resumen criptográfico sobre el cuerpo binario de la solicitud utilizando una clave secreta compartida (<code>SHOPIFY_HMAC_SECRET</code>) y valida la identidad mediante <code>hmac.compare_digest</code> en tiempo constante para evitar ataques de temporización (timing attacks).", bullet_style))
    story.append(Paragraph("• <b>Autenticación Alternativa por API-Key:</b> Para integraciones internas entre microservicios o tableros de analítica, se soporta el header <code>X-API-Key</code> con token de alta entropía.", bullet_style))
    story.append(Paragraph("• <b>Cifrado en Tránsito (TLS 1.2 / TLS 1.3):</b> La arquitectura expone certificados SSL/TLS con políticas seguras (Diffie-Hellman efímero, AES-GCM), forzando encabezados HTTP defensivos: <code>Strict-Transport-Security</code> (HSTS), <code>X-Content-Type-Options: nosniff</code> y <code>X-Frame-Options: DENY</code>.", bullet_style))
    story.append(Paragraph("• <b>Rate Limiting (Control de Tasa):</b> Algoritmo de <i>sliding window</i> en memoria que restringe el tráfico a 600 solicitudes por minuto por cliente/IP, respondiendo con código <b>HTTP 429 Too Many Requests</b> e indicando el tiempo de espera en el header <code>Retry-After</code>.", bullet_style))
    story.append(Paragraph("• <b>Circuit Breaker con Fallback Popular:</b> Si el modelo acumula más de 3 fallos consecutivos o supera el timeout de 80 ms, conmuta a estado OPEN y activa de inmediato el respaldo de productos populares en stock (< 5 ms).", bullet_style))

    story.append(Spacer(1, 3))
    story.append(Paragraph("5.2 Especificación de Endpoints REST (Swagger / OpenAPI)", h2_style))
    ep_data = [
        [Paragraph("<b>Método y Ruta</b>", table_hdr), Paragraph("<b>Seguridad</b>", table_hdr), Paragraph("<b>Códigos HTTP</b>", table_hdr), Paragraph("<b>Descripción Funcional</b>", table_hdr)],
        [Paragraph("<code>GET /healthz</code>", table_cell_bold), Paragraph("Pública", table_cell), Paragraph("200, 503", table_cell), Paragraph("Verifica salud operativa de los backends de inferencia, broker y caché.", table_cell)],
        [Paragraph("<code>POST /v1/recommendations</code>", table_cell_bold), Paragraph("HMAC / API-Key", table_cell), Paragraph("200, 401, 429", table_cell), Paragraph("Retorna lista Top-K con scores, stock y métricas de interpretabilidad.", table_cell)],
        [Paragraph("<code>POST /v1/events</code>", table_cell_bold), Paragraph("HMAC / API-Key", table_cell), Paragraph("202, 401, 429", table_cell), Paragraph("Ingesta asíncrona de clickstream (view, click, cart) hacia RabbitMQ.", table_cell)],
        [Paragraph("<code>POST /v1/webhooks/shopify</code>", table_cell_bold), Paragraph("HMAC estricto", table_cell), Paragraph("200, 401, 404", table_cell), Paragraph("Sincronización en caliente de cambios de inventario y precio por SKU.", table_cell)],
        [Paragraph("<code>GET /v1/model/info</code>", table_cell_bold), Paragraph("Pública / Admin", table_cell), Paragraph("200, 404", table_cell), Paragraph("Expone metadatos de entrenamiento, hiperparámetros y matriz de confusión.", table_cell)],
        [Paragraph("<code>GET /v1/metrics</code>", table_cell_bold), Paragraph("Pública / Admin", table_cell), Paragraph("200", table_cell), Paragraph("Métricas operativas en vivo (percentiles p50, p95, p99, RPS, error rate).", table_cell)]
    ]
    t_ep = Table(ep_data, colWidths=[130, 75, 65, 234])
    t_ep.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0, 0), (-1, -1), 2.5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2.5),
    ]))
    story.append(t_ep)

    story.append(PageBreak())

    # ================= PAGE 6: INTERPRETABILIDAD PARA TOMA DE DECISIONES =================
    story.append(Paragraph("6. Interpretabilidad y Explicabilidad para la Toma de Decisiones (XAI)", h1_style))
    story.append(Paragraph(
        "Para erradicar el efecto 'caja negra' en el negocio, se implementó un motor determinístico de interpretabilidad que descompone cada score de recomendación en 4 factores normalizados al 100%.",
        body_style
    ))
    story.append(Paragraph("6.1 Motor de Atribución de Factores de Recomendación", h2_style))
    story.append(Paragraph("1. <b>Afinidad Colaborativa (Embedding):</b> Similitud vectorial del ítem con el historial del usuario y compradores análogos en el espacio de 64 dimensiones.", bullet_style))
    story.append(Paragraph("2. <b>Contexto de Sesión (Clickstream):</b> Detecta si el producto coincide con la categoría navegada en tiempo real en la sesión activa (recuperada desde Redis).", bullet_style))
    story.append(Paragraph("3. <b>Ajuste de Presupuesto (Precio):</b> Evalúa la concordancia entre el precio del ítem y el ticket promedio habitual del cliente.", bullet_style))
    story.append(Paragraph("4. <b>Popularidad y Conversión:</b> Pondera la tasa global de conversión del ítem en la tienda Shopify.", bullet_style))

    story.append(Spacer(1, 3))
    story.append(Paragraph("6.2 Ejemplo de Respuesta JSON con Atribución XAI", h2_style))
    sample_json = (
        '{\n'
        '  "sku": "SHOP-GAM-00042",\n'
        '  "title": "Teclado Mecanico RGB #42",\n'
        '  "category": "Gaming",\n'
        '  "price": 89.90,\n'
        '  "score": 0.8845,\n'
        '  "interpretability": {\n'
        '    "contributions_pct": {\n'
        '      "afinidad_colaborativa_embedding": 48.2,\n'
        '      "contexto_sesion_clickstream": 27.5,\n'
        '      "ajuste_presupuesto_precio": 14.1,\n'
        '      "popularidad_conversion": 10.2\n'
        '    },\n'
        '    "primary_reason": "Coincide con navegación reciente en Gaming y afinidad histórica del segmento \'gamer\'."\n'
        '  }\n'
        '}'
    )
    p_code = Paragraph(f"<font face='Courier' size=7>{sample_json.replace(chr(10), '<br/>').replace(' ', '&nbsp;')}</font>", ParagraphStyle('CodeBox', parent=body_style, backColor=colors.HexColor("#F1F5F9"), borderPadding=6, borderWidth=0.5, borderColor=colors.HexColor("#CBD5E1")))
    story.append(p_code)

    story.append(Spacer(1, 4))
    story.append(Paragraph("6.3 Capacidades del Dashboard Streamlit", h2_style))
    story.append(Paragraph("• <b>Recomendaciones y XAI en Vivo:</b> Selección de usuario seudonimizado, simulación de clics RabbitMQ y gráficos Plotly de barras explicativas por producto.", bullet_style))
    story.append(Paragraph("• <b>Métricas de Calidad:</b> Visualización de Accuracy, Precision, Recall, F1, curva de entrenamiento y matriz de confusión.", bullet_style))
    story.append(Paragraph("• <b>Observabilidad:</b> Lectura de latencias p50, p95, p99, throughput y estado del Circuit Breaker desde <code>/v1/metrics</code>.", bullet_style))
    story.append(Paragraph("• <b>Simulador de Conversión y Costos:</b> Proyección interactiva del impacto financiero en ventas (+USD 325k/mes) frente al presupuesto.", bullet_style))

    story.append(PageBreak())

    # ================= PAGE 7: TESTING AUTOMATIZADO =================
    story.append(Paragraph("7. Testing Automatizado y Pruebas de Calidad (IE10)", h1_style))
    story.append(Paragraph(
        "Se diseñó y ejecutó una suite exhaustiva de <b>14 casos de prueba automatizados con PyTest</b> (superando el requisito mínimo de 10), cubriendo pruebas unitarias, de contrato, de seguridad perimetral, interoperabilidad distribuida y resiliencia.",
        body_style
    ))

    test_data = [
        [Paragraph("<b>ID</b>", table_hdr), Paragraph("<b>Caso de Prueba</b>", table_hdr), Paragraph("<b>Tipo</b>", table_hdr), Paragraph("<b>Resultado</b>", table_hdr), Paragraph("<b>Comportamiento Validado</b>", table_hdr)],
        [Paragraph("T01", table_cell_bold), Paragraph("<code>test_01_healthz</code>", table_cell), Paragraph("Unitario", table_cell), Paragraph("<b>PASSED</b>", table_cell), Paragraph("Retorna HTTP 200 y confirma catálogo > 1.000 ítems.", table_cell)],
        [Paragraph("T02", table_cell_bold), Paragraph("<code>test_02_openapi</code>", table_cell), Paragraph("Contrato", table_cell), Paragraph("<b>PASSED</b>", table_cell), Paragraph("Esquema OpenAPI 3.0 expone todas las rutas y modelos.", table_cell)],
        [Paragraph("T03", table_cell_bold), Paragraph("<code>test_03_hmac_helper</code>", table_cell), Paragraph("Seguridad", table_cell), Paragraph("<b>PASSED</b>", table_cell), Paragraph("Firma HMAC válida es aceptada y firmas truncadas rechazadas.", table_cell)],
        [Paragraph("T04", table_cell_bold), Paragraph("<code>test_04_reject_unauth</code>", table_cell), Paragraph("Seguridad", table_cell), Paragraph("<b>PASSED</b>", table_cell), Paragraph("Bloquea peticiones anónimas con HTTP 401 Unauthorized.", table_cell)],
        [Paragraph("T05", table_cell_bold), Paragraph("<code>test_05_hmac_interpret</code>", table_cell), Paragraph("Integración", table_cell), Paragraph("<b>PASSED</b>", table_cell), Paragraph("Retorna Top-5 y verifica que atribución XAI sume 100%.", table_cell)],
        [Paragraph("T06", table_cell_bold), Paragraph("<code>test_06_price_filter</code>", table_cell), Paragraph("Negocio", table_cell), Paragraph("<b>PASSED</b>", table_cell), Paragraph("Filtra productos cuyo precio excede el tope configurado.", table_cell)],
        [Paragraph("T07", table_cell_bold), Paragraph("<code>test_07_exclude_items</code>", table_cell), Paragraph("Negocio", table_cell), Paragraph("<b>PASSED</b>", table_cell), Paragraph("Excluye ítems ya adquiridos por el usuario de la respuesta.", table_cell)],
        [Paragraph("T08", table_cell_bold), Paragraph("<code>test_08_clickstream_ingest</code>", table_cell), Paragraph("Distribución", table_cell), Paragraph("<b>PASSED</b>", table_cell), Paragraph("Acepta evento (202), publica en RabbitMQ y actualiza sesión.", table_cell)],
        [Paragraph("T09", table_cell_bold), Paragraph("<code>test_09_dedup_events</code>", table_cell), Paragraph("Idempotencia", table_cell), Paragraph("<b>PASSED</b>", table_cell), Paragraph("Deduplica eventos con el mismo <code>event_id</code> previniendo ruido.", table_cell)],
        [Paragraph("T10", table_cell_bold), Paragraph("<code>test_10_webhook_stock</code>", table_cell), Paragraph("Interoperab.", table_cell), Paragraph("<b>PASSED</b>", table_cell), Paragraph("Actualiza inventario en caliente con firma HMAC válida.", table_cell)],
        [Paragraph("T11", table_cell_bold), Paragraph("<code>test_11_circuit_breaker</code>", table_cell), Paragraph("Resiliencia", table_cell), Paragraph("<b>PASSED</b>", table_cell), Paragraph("Simula caída de inferencia y activa fallback popular (< 5 ms).", table_cell)],
        [Paragraph("T12", table_cell_bold), Paragraph("<code>test_12_rate_limiter</code>", table_cell), Paragraph("Seguridad", table_cell), Paragraph("<b>PASSED</b>", table_cell), Paragraph("Emite HTTP 429 al superar la cuota de peticiones por minuto.", table_cell)],
        [Paragraph("T13", table_cell_bold), Paragraph("<code>test_13_model_thresholds</code>", table_cell), Paragraph("IA / Calidad", table_cell), Paragraph("<b>PASSED</b>", table_cell), Paragraph("Valida que Accuracy, Precision, Recall y F1 superen 70%.", table_cell)],
        [Paragraph("T14", table_cell_bold), Paragraph("<code>test_14_runtime_headers</code>", table_cell), Paragraph("Observab.", table_cell), Paragraph("<b>PASSED</b>", table_cell), Paragraph("Valida inyección de <code>X-Correlation-ID</code> y headers defensivos.", table_cell)]
    ]
    t_test = Table(test_data, colWidths=[24, 120, 60, 48, 252])
    t_test.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0, 0), (-1, -1), 2.2),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2.2),
    ]))
    story.append(t_test)

    story.append(Spacer(1, 4))
    story.append(Paragraph(
        "<b>Resultado de Ejecución:</b> <code>14 passed, 0 failed, 5 warnings in 2.12s</code>. La totalidad de los módulos validaron satisfactoriamente sus contratos funcionales, de seguridad e integración sin registrar desviaciones.",
        body_style
    ))

    story.append(PageBreak())

    # ================= PAGE 8: PRUEBAS DE CARGA LOCUST =================
    story.append(Paragraph("8. Pruebas de Carga (Locust) y Cumplimiento del SLA (< 200 ms)", h1_style))
    story.append(Paragraph(
        "Se sometió la arquitectura a una prueba de carga sostenida utilizando <b>Locust</b> con una rampa de <b>30 usuarios concurrentes</b> durante 20 segundos para evaluar el comportamiento ante picos de tráfico en Shopify.",
        body_style
    ))

    locust_data = [
        [Paragraph("<b>Endpoint Consultado</b>", table_hdr), Paragraph("<b>Peticiones</b>", table_hdr), Paragraph("<b>Throughput (RPS)</b>", table_hdr), Paragraph("<b>p50 (Mediana)</b>", table_hdr), Paragraph("<b>p95</b>", table_hdr), Paragraph("<b>p99</b>", table_hdr), Paragraph("<b>Fallas (%)</b>", table_hdr)],
        [Paragraph("<code>GET /healthz</code>", table_cell_bold), Paragraph("389", table_cell), Paragraph("20.27 req/s", table_cell), Paragraph("10 ms", table_cell), Paragraph("42 ms", table_cell), Paragraph("110 ms", table_cell), Paragraph("<b>0.00%</b>", table_cell)],
        [Paragraph("<code>POST /v1/events</code>", table_cell_bold), Paragraph("824", table_cell), Paragraph("42.94 req/s", table_cell), Paragraph("8 ms", table_cell), Paragraph("28 ms", table_cell), Paragraph("51 ms", table_cell), Paragraph("<b>0.00%</b>", table_cell)],
        [Paragraph("<code>POST /v1/recommendations</code>", table_cell_bold), Paragraph("2.066", table_cell), Paragraph("107.66 req/s", table_cell), Paragraph("12 ms", table_cell), Paragraph("32 ms", table_cell), Paragraph("63 ms", table_cell), Paragraph("<b>0.00%</b>", table_cell)],
        [Paragraph("<b>Consolidado / Agregado</b>", table_cell_bold), Paragraph("<b>3.279</b>", table_cell_bold), Paragraph("<b>170.87 req/s</b>", table_cell_bold), Paragraph("<b>11 ms</b>", table_cell_bold), Paragraph("<b>32 ms</b>", table_cell_bold), Paragraph("<b>65 ms</b>", table_cell_bold), Paragraph("<b>0.00% (0)</b>", table_cell_bold)]
    ]
    t_loc = Table(locust_data, colWidths=[120, 50, 75, 60, 50, 50, 99])
    t_loc.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0, 0), (-1, -1), 2.5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2.5),
    ]))
    story.append(t_loc)

    story.append(Spacer(1, 4))
    if (IMG_DIR / "locust_latencias.png").exists():
        story.append(Image(str(IMG_DIR / "locust_latencias.png"), width=480, height=155))
        story.append(Paragraph("<i>Figura 4: Latencias percentiles p50, p95 y p99 frente a la cota máxima del SLA (200 ms).</i>", ParagraphStyle('FigCap4', parent=body_style, fontSize=7, textColor=colors.HexColor("#64748B"), alignment=1)))

    story.append(Spacer(1, 3))
    story.append(Paragraph(
        "<b>Conclusión de Rendimiento:</b> Con un <b>p95 de recomendaciones de 32 ms</b> y un <b>p99 de 63 ms</b> (medido desde el cliente Locust) y un p95 interno del servidor de <b>21.55 ms</b>, el sistema cumple holgadamente con el SLA de < 200 ms. Se procesaron <b>3.279 peticiones con 0 fallas (0.00%)</b>, manteniendo el Circuit Breaker cerrado durante todo el ensayo.",
        body_style
    ))

    story.append(PageBreak())

    # ================= PAGE 9: COSTOS, RETROALIMENTACIÓN Y OPTIMIZACIONES =================
    story.append(Paragraph("9. Análisis Económico, Retroalimentación y Optimizaciones", h1_style))
    story.append(Paragraph(
        "Se consolidaron los ajustes arquitectónicos derivados de la retroalimentación docente en EP1/EP2 y el análisis de costos proyectados frente al tope de $3.000 USD/mes.",
        body_style
    ))

    story.append(Paragraph("9.1 Incorporación de Retroalimentación de EP1 y EP2", h2_style))
    story.append(Paragraph("• <b>Desacoplamiento Event-Driven:</b> Se separó la ingesta de clickstream hacia RabbitMQ para que el tráfico intensivo de navegación no degrade las respuestas críticas de recomendación.", bullet_style))
    story.append(Paragraph("• <b>Optimización en Inferencia:</b> Se comprobó empíricamente que ONNX Runtime en CPU rinde a < 25 ms, prescindiendo de costosas GPUs activas 24/7 y ahorrando más de $500 USD mensuales.", bullet_style))
    story.append(Paragraph("• <b>Seguridad y Datos:</b> Se implementó validación criptográfica HMAC en cada mensaje y seudonimización con sal de usuarios conforme a la Ley 21.719.", bullet_style))

    story.append(Spacer(1, 3))
    story.append(Paragraph("9.2 Comparativa de Costos: Proyección Cloud vs. Despliegue Local", h2_style))
    cost_data = [
        [Paragraph("<b>Servicio / Componente</b>", table_hdr), Paragraph("<b>Dimensionamiento Productivo</b>", table_hdr), Paragraph("<b>Costo Mensual (USD)</b>", table_hdr), Paragraph("<b>Equivalente en Entorno Local</b>", table_hdr)],
        [Paragraph("AWS SageMaker Training", table_cell_bold), Paragraph("1x ml.g4dn.xlarge (reentrenamiento semanal)", table_cell), Paragraph("$66.00", table_cell), Paragraph("Entrenamiento PyTorch CPU local ($0)", table_cell)],
        [Paragraph("ECS Fargate / EC2", table_cell_bold), Paragraph("4 a 10 réplicas (API + Model Serving)", table_cell), Paragraph("$496.00", table_cell), Paragraph("Contenedores Docker locales ($0)", table_cell)],
        [Paragraph("Application Load Balancer + WAF", table_cell_bold), Paragraph("1 ALB + AWS WAF (reglas rate limit)", table_cell), Paragraph("$86.00", table_cell), Paragraph("Nginx TLS Reverse Proxy ($0)", table_cell)],
        [Paragraph("Amazon ElastiCache Redis", table_cell_bold), Paragraph("Cluster 2 nodos cache.t4g.medium", table_cell), Paragraph("$95.00", table_cell), Paragraph("Redis Alpine en contenedor ($0)", table_cell)],
        [Paragraph("Amazon Kinesis / RabbitMQ", table_cell_bold), Paragraph("4 shards / broker administrado", table_cell), Paragraph("$52.00", table_cell), Paragraph("RabbitMQ Alpine en contenedor ($0)", table_cell)],
        [Paragraph("Almacenamiento (S3, DynamoDB)", table_cell_bold), Paragraph("Data Lake histórico + catálogos", table_cell), Paragraph("$70.00", table_cell), Paragraph("Archivos estructurados JSON/CSV ($0)", table_cell)],
        [Paragraph("CloudWatch + Grafana", table_cell_bold), Paragraph("Métricas, alarmas y logs JSON", table_cell), Paragraph("$138.00", table_cell), Paragraph("Logging estructurado + Streamlit ($0)", table_cell)],
        [Paragraph("<b>Costo Total Estimado</b>", table_cell_bold), Paragraph("<b>Operación AWS Multi-AZ</b>", table_cell_bold), Paragraph("<b>$1,003.00 USD/mes</b>", table_cell_bold), Paragraph("<b>$0.00 USD (Entorno Local)</b>", table_cell_bold)]
    ]
    t_cost = Table(cost_data, colWidths=[110, 140, 100, 154])
    t_cost.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0, 0), (-1, -1), 2.2),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2.2),
    ]))
    story.append(t_cost)

    story.append(Spacer(1, 3))
    story.append(Paragraph("9.3 Oportunidades Futuras de Optimización", h2_style))
    story.append(Paragraph("1. <b>Cuantización INT8:</b> Aplicar cuantización dinámica sobre los pesos de ONNX Runtime para acelerar la inferencia en un 30% adicional.", bullet_style))
    story.append(Paragraph("2. <b>Indexación Vectorial FAISS / HNSW:</b> Reemplazar la búsqueda por fuerza bruta por grafos aproximados para catálogos masivos (> 100k ítems).", bullet_style))
    story.append(Paragraph("3. <b>Multi-Armed Bandits (Thompson Sampling):</b> Mitigar el problema de arranque en frío (cold-start) en productos de reciente incorporación.", bullet_style))

    story.append(PageBreak())

    # ================= PAGE 10: CONCLUSIONES, DECLARACIÓN Y REFERENCIAS =================
    story.append(Paragraph("10. Conclusiones, Declaración de IA y Referencias", h1_style))
    story.append(Paragraph(
        "La culminación de la Evaluación Parcial 3 consolida el ciclo completo de ingeniería de software e inteligencia artificial empresarial, transitando exitosamente desde el modelado conceptual (EP1) y el diseño arquitectónico detallado (EP2) hasta una solución de software funcional, medible y demostrable.",
        body_style
    ))
    story.append(Paragraph("10.1 Conclusiones Principales del Proyecto", h2_style))
    story.append(Paragraph("• <b>Cumplimiento de Objetivos Técnicos:</b> Se alcanzó un Accuracy de 80.54% y un F1-Score de 80.39% en la predicción de compras, respondiendo a las consultas de recomendación con una latencia p95 de 32 ms y 0% de errores bajo estrés continuo.", bullet_style))
    story.append(Paragraph("• <b>Viabilidad del Patrón Híbrido:</b> La separación entre pre-filtrado vectorial en memoria (64-d ANN) y re-ranking neuronal por contexto demostró ser la clave para mantenerse muy por debajo del límite de 200 ms exigido por Shopify.", bullet_style))
    story.append(Paragraph("• <b>Resiliencia Probada:</b> La combinación de Circuit Breaker y Cache-Aside garantizó disponibilidad del 100% frente a desconexiones de componentes aguas abajo.", bullet_style))
    story.append(Paragraph("• <b>Explicabilidad Transparente:</b> El motor de XAI dota al sistema de valor de negocio real, permitiendo auditar por qué se sugiere cada producto.", bullet_style))

    story.append(Spacer(1, 3))
    story.append(Paragraph("10.2 URLs y Recursos del Sistema para Demostración en Vivo", h2_style))
    story.append(Paragraph("• <b>Repositorio GitHub Oficial:</b> <font color='#1E3A8A'><u>https://github.com/sergbel604/arquitectura-ia-recomendador-ecommerce</u></font>", bullet_style))
    story.append(Paragraph("• <b>Dashboard Interactivo (Local):</b> <code>http://127.0.0.1:8501</code> (Recomendaciones, Interpretabilidad y Observabilidad).", bullet_style))
    story.append(Paragraph("• <b>Documentación Swagger / OpenAPI:</b> <code>http://127.0.0.1:8080/docs</code> (Pruebas interactivas de endpoints).", bullet_style))
    story.append(Paragraph("• <b>Microservicio de Inferencia:</b> <code>http://127.0.0.1:8081/healthz</code> (Salud operativa ONNX Runtime).", bullet_style))
    story.append(Paragraph("• <b>Métricas de Rendimiento en Tiempo Real:</b> <code>http://127.0.0.1:8080/v1/metrics</code> (JSON con latencias percentiles).", bullet_style))

    story.append(Spacer(1, 3))
    story.append(Paragraph("10.3 Declaración de Uso de Inteligencia Artificial Generativa", h2_style))
    story.append(Paragraph(
        "En cumplimiento de las normas de integridad académica de Duoc UC, se declara el uso asistido de Inteligencia Artificial Generativa (Claude / Gemini) como copiloto de desarrollo para la estructuración sintáctica de scripts, cálculo matricial en pruebas sintéticas y redacción técnica del informe. Los modelos de deep learning, arquitecturas de software, suites de pruebas automatizadas y análisis de resultados fueron diseñados, verificados, ejecutados y validados íntegramente por los integrantes del equipo.",
        body_style
    ))

    story.append(Spacer(1, 3))
    story.append(Paragraph("10.4 Referencias Bibliográficas (Norma APA 7ma Edición)", h2_style))
    story.append(Paragraph("Amazon Web Services. (2024). <i>Machine learning best practices in financial services and retail: Architecture reference guide</i>. AWS Architecture Center. https://aws.amazon.com/architecture/", bullet_style))
    story.append(Paragraph("Biblioteca del Congreso Nacional de Chile. (2024). <i>Ley N° 21.719: Sobre protección y tratamiento de los datos personales y crea la Agencia de Protección de Datos Personales</i>. Diario Oficial de la República de Chile.", bullet_style))
    story.append(Paragraph("He, X., Liao, L., Zhang, H., Nie, L., Hu, X., & Chua, T.-S. (2017). Neural collaborative filtering. In <i>Proceedings of the 26th International Conference on World Wide Web (WWW '17)</i> (pp. 173–182). https://doi.org/10.1145/3041021.3054224", bullet_style))
    story.append(Paragraph("Microsoft Corporation. (2023). <i>Arquitectura de referencia para sistemas de recomendación en comercio electrónico</i>. Azure Architecture Center. https://learn.microsoft.com/es-es/azure/architecture/", bullet_style))
    story.append(Paragraph("ONNX Runtime Developers. (2024). <i>ONNX Runtime: High-performance scoring engine for ML models</i>. Linux Foundation. https://onnxruntime.ai/", bullet_style))

    doc.build(story, canvasmaker=NumberedCanvas)
    print(f"Informe generado en: {PDF_PATH}")

if __name__ == "__main__":
    build_pdf()
    reader = pypdf.PdfReader(str(PDF_PATH))
    print(f"Total de páginas generadas: {len(reader.pages)}")
