# SpeechBrain ECAPA voice embed — green account SageMaker
# Build via CodeBuild (no local Docker): scripts/deploy-voice-embed-endpoint.ps1
#
# Base: AWS DLC PyTorch 2.5.1 CPU py311 (native torch.amp.custom_fwd(device_type=...))
# Tag SSOT: AWS blog / ECR paths — 2.5.1-cpu-py311-ubuntu22.04-sagemaker
# Research: RESEARCH-NOTES.md
FROM 763104351884.dkr.ecr.us-east-1.amazonaws.com/pytorch-inference:2.5.1-cpu-py311-ubuntu22.04-sagemaker

USER root
RUN pip install --no-cache-dir \
    "speechbrain>=1.0.2" \
    "huggingface_hub>=0.23.0" \
    "soundfile" \
    "numpy"

# Bake model weights into image (first build downloads from HF)
RUN mkdir -p /opt/ml/model/ecapa /opt/ml/model/code /opt/ml/code && \
    python -c "from speechbrain.inference.speaker import EncoderClassifier; \
    EncoderClassifier.from_hparams(source='speechbrain/spkrec-ecapa-voxceleb', savedir='/opt/ml/model/ecapa')"

# PyTorch DLC: handlers under /opt/ml/model/code + SAGEMAKER_PROGRAM
COPY inference.py /opt/ml/model/code/inference.py
COPY inference.py /opt/ml/code/inference.py

ENV SAGEMAKER_PROGRAM=inference.py
ENV SAGEMAKER_SUBMIT_DIRECTORY=/opt/ml/code
ENV SAGEMAKER_CONTAINER_LOG_LEVEL=20
ENV MKL_THREADING_LAYER=GNU
ENV TS_DEFAULT_WORKERS_PER_MODEL=1
