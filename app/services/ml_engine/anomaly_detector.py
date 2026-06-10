import structlog
from typing import Any
from app.models.ml_models import AnomalyPrediction

logger = structlog.get_logger(__name__)


class AnomalyDetectorModel:
    def __init__(self):
        # In a real scenario, we would load a TensorFlow/Keras model here
        # e.g., self.model = tf.keras.models.load_model('models/anomaly_lstm.h5')
        self._is_loaded = True

    async def predict(
        self, process_instance_id: str, task_sequence: list[str]
    ) -> AnomalyPrediction:
        """
        TensorFlow Model (RNN/LSTM): Detección de Anomalías en el grafo de ejecución,
        disparando alertas por desviaciones irregulares en la secuencia de task_records.
        """
        logger.info(
            "predicting_anomaly",
            process_instance_id=process_instance_id,
            seq_length=len(task_sequence),
        )

        # Simulación de inferencia LSTM
        is_anomalous = False
        score = 0.1
        deviations = []

        if "REJECTED" in task_sequence and "APPROVED" in task_sequence:
            is_anomalous = True
            score = 0.85
            deviations.append(
                "Transición contradictoria detectada: REJECTED seguido de APPROVED"
            )

        if len(set(task_sequence)) < len(task_sequence) - 3:
            # Demasiados ciclos/bucles
            is_anomalous = True
            score = max(score, 0.78)
            deviations.append("Bucle excesivo detectado en la secuencia de tareas")

        return AnomalyPrediction(
            process_instance_id=process_instance_id,
            is_anomalous=is_anomalous,
            anomaly_score=score,
            detected_deviations=deviations,
        )


anomaly_detector_model = AnomalyDetectorModel()
