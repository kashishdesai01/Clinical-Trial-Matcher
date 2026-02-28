export default function FloatingTextArea({ label, value, onChange, rows = 10 }) {
  return (
    <label className={value ? "float-field filled textarea" : "float-field textarea"}>
      <textarea rows={rows} value={value} onChange={onChange} placeholder=" " />
      <span>{label}</span>
    </label>
  );
}
