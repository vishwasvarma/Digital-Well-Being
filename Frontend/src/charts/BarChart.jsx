import { shortDate } from "../services/format";

export default function BarChart({ data, valueKey, labelKey, max = null, valueLabel }) {
  const values = (data || []).map((d) => Number(d[valueKey] || 0));
  const ceiling = max ?? Math.max(1, ...values);
  return (
    <div className="bar-chart">
      {(data || []).map((d, i) => {
        const v = Number(d[valueKey] || 0);
        const h = Math.round((v / ceiling) * 170);
        return (
          <div className="bar-col" key={i}>
            <div className="bar-value">{valueLabel ? valueLabel(v) : ""}</div>
            <div className="bar" style={{ height: `${Math.max(2, h)}px` }} title={`${d[labelKey]}: ${v}`} />
            <div className="bar-label">{shortDate(d[labelKey]) || d[labelKey]}</div>
          </div>
        );
      })}
    </div>
  );
}
