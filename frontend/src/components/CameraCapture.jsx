import { useCamera } from "../hooks/useCamera";
import "./css/CameraCapture.css"

export default function CameraCapture({ onCapture, onError, disabled }) {
  const { videoRef, active, error, start, stop, capture } = useCamera();

  const handleCapture = async () => {
    try {
      onCapture(await capture());
    } catch (e) {
      onError(e.message);
    }
  };

  return (
    <div className="camera">
      {active ? (
        <>
          <video ref={videoRef} autoPlay playsInline muted className="video" />
          <div className="row">
            <button className="btn primary" onClick={handleCapture}>Take photo</button>
            <button className="btn ghost" onClick={stop}>Cancel</button>
          </div>
        </>
      ) : (
        <button className="btn primary" id="camera-button" onClick={start} disabled={disabled}>
          Open camera
        </button>
      )}
      {error && <p className="hint error-text">{error}</p>}
    </div>
  );
}