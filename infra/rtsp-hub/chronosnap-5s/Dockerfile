# Same reviewed upstream release as the independent standard ChronoSnap service.
FROM ghcr.io/kernelkaribou/chronosnap:3.9.1@sha256:789a39868f266135e3660c7566c79911b19f6ba94c6635783cc763a612758aa7
COPY interval_patch.py /tmp/interval_patch.py
RUN python /tmp/interval_patch.py && rm /tmp/interval_patch.py
