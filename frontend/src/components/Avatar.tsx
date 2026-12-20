import { useState } from "react";

import type { PublicUser } from "../types/api";

export function Avatar({ user, className = "size-10" }: { user: PublicUser; className?: string }) {
  const [broken, setBroken] = useState(false);
  const shape = `${className} shrink-0 rounded-full`;
  if (user.photo_url && !broken) {
    return (
      <img src={user.photo_url} alt="" className={`${shape} object-cover`} onError={() => setBroken(true)} />
    );
  }
  return (
    <span aria-hidden="true" className={`${shape} grid place-items-center bg-ink text-white`}>
      {[...user.name][0]?.toUpperCase()}
    </span>
  );
}
