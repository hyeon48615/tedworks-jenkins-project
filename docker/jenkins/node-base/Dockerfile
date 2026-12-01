FROM ubuntu:22.04

RUN apt-get update \
  && apt-get install -y \
    openjdk-21-jre \
    python3 \
    python3-requests \
    python3-serial \
    android-tools-adb

# Jenkins 사용자 생성 및 폴더/권한 설정
RUN useradd -m -s /bin/bash jenkins \
  # Jenkins home 디렉토리 권한 설정
  && chown -R jenkins:jenkins /home/jenkins \
  # Jenkins agent 폴더 생성
  && mkdir -p /home/jenkins/agent \
  # Jenkins data 폴더 생성
  && mkdir -p /home/jenkins/data \
  && chown -R jenkins:jenkins /home/jenkins/data \
  && chmod 750 /home/jenkins/data

  # apt-get install python3-모듈 VS pip install 모듈
  # 출처: OS(우분투) 공식 저장소 / 파이썬 공식 저장소
  # 버전: OS 배포판 기준 / 최신 버전 또는 지정 가능
  # 종류: 주요 패키지 제공 / 거의 모든 패키지 제공
  # 충돌: OS 파이썬과 100% 호환 / 최근 우분투에서는 에러 발생
  # 빌드: 컴파일된 바이너리 파일로 빠름 / 빌드 시간 소요

RUN groupadd -f dialout \
    && groupadd -f plugdev \
    && usermod -aG dialout,plugdev jenkins
# dialout: serial 권한
# plugdev: usb 권한(adb)