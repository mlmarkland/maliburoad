# SpeechBrain ECAPA voice embed — green account SageMaker
# Build via CodeBuild (no local Docker): scripts/deploy-voice-embed-endpoint.ps1
# DLC 2.1 — inference.py shims torch.amp.custom_fwd(device_type=...)
FROM 763104351884.dkr.ecr.us-east-1.amazonaws.com/pytorch-inference:2.1.0-cpu-py310-ubuntu20.04-sagemaker

USER root
# Latest SpeechBrain + compatible hub; inference.py patches torch.amp.custom_fwd for DLC torch 2.1
RUN pip install --no-cache-dir \
    "speechbrain>=1.0.2" \
    "huggingface_hub>=0.23.0" \
    "soundfile" \
    "numpy"

# Bake model weights into image (first build downloads from HF)
RUN mkdir -p /opt/ml/model/ecapa /opt/ml/model/code /opt/ml/code && \
    python -c "from speechbrain.inference.speaker import EncoderClassifier; \
    EncoderClassifier.from_hparams(source='speechbrain/spkrec-ecapa-voxceleb', savedir='/opt/ml/model/ecapa')"

# PyTorch DLC looks for handlers under /opt/ml/model/code OR SAGEMAKER_PROGRAM path
COPY inference.py /opt/ml/model/code/inference.py
COPY inference.py /opt/ml/code/inference.py

ENV SAGEMAKER_PROGRAM=inference.py
ENV SAGEMAKER_SUBMIT_DIRECTORY=/opt/ml/code
ENV SAGEMAKER_CONTAINER_LOG_LEVEL=20
ENV MKL_THREADING_LAYER=GNU
# Prevent default .pt scan path confusion when ModelDataUrl empty
ENV TS_DEFAULT_WORKERS_PER_MODEL=1
