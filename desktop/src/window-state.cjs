"use strict";
function restoreBounds(saved, displays) {
  const rectangles = (Array.isArray(displays) ? displays : [])
    .map((display) => display.workArea || display)
    .filter(
      (area) =>
        area &&
        ["x", "y", "width", "height"].every((key) =>
          Number.isFinite(area[key]),
        ) &&
        area.width > 0 &&
        area.height > 0,
    );
  if (!rectangles.length)
    rectangles.push({ x: 0, y: 0, width: 1280, height: 800 });
  const candidate = saved?.bounds || saved || {};
  const valid =
    ["x", "y", "width", "height"].every(
      (key) =>
        Number.isFinite(candidate[key]) && Math.abs(candidate[key]) < 1000000,
    ) &&
    candidate.width > 0 &&
    candidate.height > 0;
  let area = rectangles[0],
    intersection = 0;
  if (valid)
    for (const rectangle of rectangles) {
      const overlap =
        Math.max(
          0,
          Math.min(
            candidate.x + candidate.width,
            rectangle.x + rectangle.width,
          ) - Math.max(candidate.x, rectangle.x),
        ) *
        Math.max(
          0,
          Math.min(
            candidate.y + candidate.height,
            rectangle.y + rectangle.height,
          ) - Math.max(candidate.y, rectangle.y),
        );
      if (overlap > intersection) {
        area = rectangle;
        intersection = overlap;
      }
    }
  const clamp = (value, min, max) => Math.max(min, Math.min(max, value));
  const width = Math.round(
    clamp(
      valid ? candidate.width : 1280,
      Math.min(900, area.width),
      area.width,
    ),
  );
  const height = Math.round(
    clamp(
      valid ? candidate.height : 860,
      Math.min(640, area.height),
      area.height,
    ),
  );
  const x = Math.round(
    clamp(
      valid && intersection ? candidate.x : area.x + (area.width - width) / 2,
      area.x,
      area.x + area.width - width,
    ),
  );
  const y = Math.round(
    clamp(
      valid && intersection ? candidate.y : area.y + (area.height - height) / 2,
      area.y,
      area.y + area.height - height,
    ),
  );
  return { x, y, width, height, maximized: saved?.maximized === true };
}
function classifyLoadError(code, description = "") {
  const message = String(description);
  if ((code <= -200 && code >= -299) || /ERR_(CERT|SSL)_/i.test(message))
    return "tls";
  if (
    [-105, -106, -109, -137].includes(code) ||
    /ERR_(INTERNET_DISCONNECTED|NAME_NOT_RESOLVED|ADDRESS_UNREACHABLE)/i.test(
      message,
    )
  )
    return "offline";
  return "load";
}

module.exports={restoreBounds,classifyLoadError};
