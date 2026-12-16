import "./css/ImagePreview.css";
export default function ImagePreview({ src, loading, onRetake }) {
  return (
    <div className="preview">
      <img src={src} alt="Vehicle plate" />
      {loading && (
        <div className="overlay">
          <div className="spinner" />
          <span>Reading plate…</span>
        </div>
      )}
      <button className="btn ghost" onClick={onRetake} disabled={loading}>
        Retake / choose another
      </button>
    </div>
  );
}