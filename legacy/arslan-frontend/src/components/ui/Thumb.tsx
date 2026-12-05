/** Shared gradient-monogram thumbnail, same visual language as the POS
 *  product cards, reused anywhere a product needs a thumb without a
 *  real uploaded image. */
export function Thumb({ name, size = 40 }: { name: string; size?: number }) {
  return (
    <div className="thumb-monogram" style={{ width: size, height: size, borderRadius: size * 0.28 }}>
      <span style={{ fontSize: size * 0.42 }}>{name.charAt(0).toUpperCase()}</span>
    </div>
  );
}
