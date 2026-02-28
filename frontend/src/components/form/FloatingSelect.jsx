export default function FloatingSelect({ label, value, onChange, options }) {
  return (
    <label className={value ? "float-field filled" : "float-field"}>
      <select value={value} onChange={onChange}>
        {options.map((item) => (
          <option key={item.value} value={item.value}>
            {item.label}
          </option>
        ))}
      </select>
      <span>{label}</span>
    </label>
  );
}
