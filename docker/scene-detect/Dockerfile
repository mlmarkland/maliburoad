FROM public.ecr.aws/amazonlinux/amazonlinux:2023

RUN dnf install -y python3.12 python3.12-pip awscli tar xz && dnf clean all

RUN pip3.12 install --no-cache-dir scenedetect==0.6.4 opencv-python-headless==4.10.0.84 Pillow==11.1.0 boto3==1.35.99

RUN curl -sL https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-amd64-static.tar.xz \
    | tar -xJ --strip-components=1 -C /usr/local/bin --wildcards '*/ffmpeg' '*/ffprobe'

COPY run_detect.py /app/run_detect.py

WORKDIR /app
ENTRYPOINT ["python3.12", "/app/run_detect.py"]