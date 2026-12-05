import { categoryColors } from "@/lib/category-color";

export function CategoryBadge({ name }: { name: string }) {
  const [a, b] = categoryColors(name);
  return (
    <span
      className="category-badge"
      style={{ background: `linear-gradient(135deg, ${a}26, ${b}26)`, color: a, borderColor: `${a}55` }}
    >
      {name}
    </span>
  );
}
