export default function FloatingInput({ label, value, onChange, type = "text", placeholder = "" }) {
  return (
    <label className={value ? "float-field filled" : "float-field"}>
      <input type={type} value={value} onChange={onChange} placeholder=" " />
      <span>{label}</span>
      {placeholder ? <small>{placeholder}</small> : null}
    </label>
  );
}
