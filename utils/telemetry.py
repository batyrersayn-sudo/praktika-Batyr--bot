import uuid
import logging
from opentelemetry import trace, metrics
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader, ConsoleMetricExporter
from opentelemetry.sdk.resources import Resource
 
logger = logging.getLogger(__name__)
 
# Resource — имя сервиса
resource = Resource.create({"service.name": "batyr-ai-bot"})
 
# Трейсинг
tracer_provider = TracerProvider(resource=resource)
tracer_provider.add_span_processor(
    BatchSpanProcessor(ConsoleSpanExporter())  # выводим в консоль
)
trace.set_tracer_provider(tracer_provider)
 
# Метрики
metric_reader = PeriodicExportingMetricReader(
    ConsoleMetricExporter(),
    export_interval_millis=30000
)
meter_provider = MeterProvider(
    resource=resource,
    metric_readers=[metric_reader]
)
metrics.set_meter_provider(meter_provider)
 
# Хелперы
tracer = trace.get_tracer("batyr-ai")
meter = metrics.get_meter("batyr-ai")
 
# Счётчики метрик
request_counter = meter.create_counter(
    "bot.requests.total",
    description="Всего запросов к боту"
)
error_counter = meter.create_counter(
    "bot.errors.total",
    description="Всего ошибок"
)
response_time = meter.create_histogram(
    "bot.response.duration",
    description="Время ответа в секундах",
    unit="s"
)
 
 
def new_request_id() -> str:
    """Генерирует уникальный ID запроса."""
    return str(uuid.uuid4())[:8]
 
 
def trace_request(user_id: int, message: str, request_id: str = None):
    """Создаёт span для запроса пользователя."""
    if not request_id:
        request_id = new_request_id()
    
    span = tracer.start_span("bot.request")
    span.set_attribute("user.id", user_id)
    span.set_attribute("message.length", len(message))
    span.set_attribute("request.id", request_id)
    request_counter.add(1, {"user_id": str(user_id)})
    return span, request_id