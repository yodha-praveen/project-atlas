export function PlaceholderPage({
  title,
  description,
}: {
  title: string;
  description: string;
}) {
  return (
    <div className="card">
      <h1>{title}</h1>
      <p className="muted">{description}</p>
    </div>
  );
}
