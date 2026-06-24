const FaceEngine = (() => {
  let faceLandmarker = null;
  let running = false;
  let earHistory = [];
  let blinkDetected = false;

  const RIGHT_EYE = [33, 160, 158, 133, 153, 144];
  const LEFT_EYE = [362, 385, 387, 263, 373, 380];
  const EAR_BLINK_THRESHOLD = 0.21;

  async function init() {
    // NEW: Dynamically import the MediaPipe ES Module directly
    const { FilesetResolver, FaceLandmarker } = await import(
      "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14"
    );

    const vision = await FilesetResolver.forVisionTasks(
      "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14/wasm"
    );
    
    faceLandmarker = await FaceLandmarker.createFromOptions(vision, {
      baseOptions: {
        modelAssetPath:
          "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task",
        delegate: "GPU",
      },
      runningMode: "VIDEO",
      numFaces: 1,
    });
  }

  function dist(a, b) {
    return Math.hypot(a.x - b.x, a.y - b.y);
  }

  function eyeAspectRatio(lm, idx) {
    const [p1, p2, p3, p4, p5, p6] = idx.map((i) => lm[i]);
    return (dist(p2, p6) + dist(p3, p5)) / (2 * dist(p1, p4));
  }

  function resetLivenessWindow() {
    earHistory = [];
    blinkDetected = false;
  }

  function start(video, { onFrame } = {}) {
    running = true;
    function loop() {
      if (!running) return;
      if (video.readyState >= 2 && faceLandmarker) {
        const result = faceLandmarker.detectForVideo(video, performance.now());
        if (result.faceLandmarks && result.faceLandmarks.length > 0) {
          const lm = result.faceLandmarks[0];
          const ear = (eyeAspectRatio(lm, RIGHT_EYE) + eyeAspectRatio(lm, LEFT_EYE)) / 2;
          earHistory.push(ear);
          if (earHistory.length > 30) earHistory.shift();

          if (earHistory.length >= 3) {
            const [a, b, c] = earHistory.slice(-3);
            if (b < EAR_BLINK_THRESHOLD && a >= EAR_BLINK_THRESHOLD && c >= EAR_BLINK_THRESHOLD) {
              blinkDetected = true;
            }
          }
          onFrame && onFrame({ ear, blinkDetected, faceFound: true });
        } else {
          onFrame && onFrame({ ear: null, blinkDetected, faceFound: false });
        }
      }
      requestAnimationFrame(loop);
    }
    loop();
  }

  function stop() { running = false; }

  function hasLiveBlink() { return blinkDetected; }

  function captureFrameBlob(video) {
    const c = document.createElement("canvas");
    c.width = video.videoWidth;
    c.height = video.videoHeight;
    c.getContext("2d").drawImage(video, 0, 0);
    return new Promise((resolve) => c.toBlob(resolve, "image/jpeg", 0.9));
  }

  return { init, start, stop, hasLiveBlink, resetLivenessWindow, captureFrameBlob };
})();