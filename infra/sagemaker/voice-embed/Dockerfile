# SpeechBrain ECAPA voice embed — green account SageMaker
# Build (from this directory, Linux/amd64):
#   docker build --platform linux/amd64 -t maliburoad-voice-embed:latest .
FROM 763104351884.dkr.ecr.us-east-1.amazonaws.com/pytorch-inference:2.1.0-cpu-py310-ubuntu20.04-sagemaker

USER root
RUN pip install --no-cache-dir \
    "speechbrain>=1.0.0" \
    "torchaudio>=2.1.0" \
    "soundfile" \
    "numpy"

# Bake model weights into image (first build downloads from HF)
RUN python -c "from speechbrain.inference.speaker import EncoderClassifier; \
    EncoderClassifier.from_hparams(source='speechbrain/spkrec-ecapa-voxceleb', savedir='/opt/ml/model/ecapa')"

COPY inference.py /opt/ml/code/inference.py
ENV SAGEMAKER_PROGRAM=inference.py

# SpeechBrain needs write for temp
ENV MKL_THREADING_LAYER=GNU
