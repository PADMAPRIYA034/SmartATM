const GestureEngine = (() => {
  let handLandmarker = null;
  let running = false;
  let stableCount = null;
  let stableStreak = 0;
  let lastFired = null;
  
  // THE RACE-CONDITION FIX: Increased from 12 to 40.
  // The system now waits ~1.2 seconds to ensure your hand is fully formed.
  const STABLE_FRAMES_NEEDED = 40; 

  const CONNECTIONS = [
    [0,1],[1,2],[2,3],[3,4],          
    [0,5],[5,6],[6,7],[7,8],          
    [5,9],[9,10],[10,11],[11,12],     
    [9,13],[13,14],[14,15],[15,16],   
    [13,17],[17,18],[18,19],[19,20],  
    [0,17],
  ];

  async function init() {
    const { FilesetResolver, HandLandmarker } = await import(
      "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14"
    );
    const vision = await FilesetResolver.forVisionTasks(
      "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14/wasm"
    );
    handLandmarker = await HandLandmarker.createFromOptions(vision, {
      baseOptions: {
        modelAssetPath:
          "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task",
        delegate: "GPU",
      },
      runningMode: "VIDEO",
      numHands: 1,
    });
  }

  // THE MATH FIX: Much smarter knuckle-tracking that ignores wrist angles
  function countExtendedFingers(lm) {
    let count = 0;
    
    // Check the 4 long fingers by comparing the Tip to the lower Knuckle
    if (lm[8].y < lm[6].y) count++;  // Index
    if (lm[12].y < lm[10].y) count++; // Middle
    if (lm[16].y < lm[14].y) count++; // Ring
    if (lm[20].y < lm[18].y) count++; // Pinky

    // Check the thumb by measuring if it is stretched horizontally away from the palm
    const thumbDistX = Math.abs(lm[4].x - lm[9].x);
    const palmWidth = Math.abs(lm[5].x - lm[17].x);
    if (thumbDistX > palmWidth) count++;

    return count;
  }

  function drawSkeleton(ctx, lm, w, h) {
    ctx.strokeStyle = "rgba(45, 212, 191, 0.9)";
    ctx.lineWidth = 2;
    CONNECTIONS.forEach(([a, b]) => {
      ctx.beginPath();
      ctx.moveTo(lm[a].x * w, lm[a].y * h);
      ctx.lineTo(lm[b].x * w, lm[b].y * h);
      ctx.stroke();
    });
    ctx.fillStyle = "#f2a93c";
    lm.forEach((p) => {
      ctx.beginPath();
      ctx.arc(p.x * w, p.y * h, 3, 0, Math.PI * 2);
      ctx.fill();
    });
  }

  function start(video, canvas, { onStableGesture, onLiveCount }) {
    running = true;
    const ctx = canvas.getContext("2d");

    function loop() {
      if (!running) return;
      if (video.readyState >= 2 && handLandmarker) {
        canvas.width = video.videoWidth;
        canvas.height = video.videoHeight;
        ctx.clearRect(0, 0, canvas.width, canvas.height);

        const result = handLandmarker.detectForVideo(video, performance.now());
        if (result.landmarks && result.landmarks.length > 0) {
          const lm = result.landmarks[0];
          drawSkeleton(ctx, lm, canvas.width, canvas.height);
          
          const count = countExtendedFingers(lm);
          onLiveCount && onLiveCount(count);

          if (count === stableCount) {
            stableStreak++;
          } else {
            stableCount = count;
            stableStreak = 1; // Reset streak if finger count changes!
          }
          
          if (stableStreak === STABLE_FRAMES_NEEDED && stableCount !== lastFired) {
            lastFired = stableCount;
            onStableGesture && onStableGesture(stableCount);
          }
        } else {
          onLiveCount && onLiveCount(null);
          stableCount = null;
          stableStreak = 0;
          lastFired = null;
        }
      }
      requestAnimationFrame(loop);
    }
    loop();
  }

  function stop() { running = false; }
  function resetDebounce() { lastFired = null; }

  return { init, start, stop, resetDebounce };
})();