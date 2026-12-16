import { useCallback, useEffect, useRef, useState } from "react";
import { canvasToFile } from "../utils/image";

export function useCamera() {
  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const [active, setActive] = useState(false);
  const [error, setError] = useState("");

  const stop = useCallback(() => {
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    setActive(false);
  }, []);

  const start = useCallback(async () => {
    setError("");
    if (!navigator.mediaDevices?.getUserMedia) {
      setError("This browser cannot access the camera");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: "environment" }, width: { ideal: 1920 } },
        audio: false,
      });
      streamRef.current = stream;
      setActive(true);
      // the <video> element mounts after `active` flips, so attach in an effect below
    } catch (e) {
      setError(
        e.name === "NotAllowedError"
          ? "Camera permission was denied. Allow it in the browser settings."
          : "No camera found or it is already in use"
      );
    }
  }, []);

  useEffect(() => {
    if (active && videoRef.current && streamRef.current) {
      videoRef.current.srcObject = streamRef.current;
    }
  }, [active]);

  useEffect(() => stop, [stop]); // release the camera on unmount

  const capture = useCallback(async () => {
    const video = videoRef.current;
    if (!video || !video.videoWidth) throw new Error("Camera is not ready yet");
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext("2d").drawImage(video, 0, 0);
    const file = await canvasToFile(canvas);
    stop();
    return file;
  }, [stop]);

  return { videoRef, active, error, start, stop, capture };
}