import React, { useEffect, useRef, useState } from "react";
import { useApp } from "../lib/context.js";

const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const KIND = { reviews: "--ipe", handbook_D: "--azul", conversations: "--azul-2" };

/* Every chunk as a dot on a 2D map; the question lands as a star with lines to its nearest neighbours. */
export default function Galaxy({ points, located, busy }) {
  const { theme } = useApp();
  const wrap = useRef(null);
  const base = useRef(null);
  const over = useRef(null);
  const [size, setSize] = useState({ w: 0, h: 0 });

  useEffect(() => {
    const node = wrap.current;
    if (!node) return undefined;
    const measure = () => {
      const rect = node.getBoundingClientRect();
      if (rect.width > 0 && rect.height > 0) setSize({ w: Math.round(rect.width), h: Math.round(rect.height) });
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  const pad = 14;
  const px = (p) => pad + p.x * (size.w - 2 * pad);
  const py = (p) => pad + p.y * (size.h - 2 * pad);

  useEffect(() => {
    const canvas = base.current;
    if (!canvas || !points || !size.w) return;
    const ratio = window.devicePixelRatio || 1;
    canvas.width = size.w * ratio;
    canvas.height = size.h * ratio;
    const ctx = canvas.getContext("2d");
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    ctx.clearRect(0, 0, size.w, size.h);
    for (const index of ["reviews", "conversations", "handbook_D"]) {
      ctx.fillStyle = css(KIND[index]);
      ctx.globalAlpha = index === "reviews" ? 0.3 : index === "conversations" ? 0.38 : 0.95;
      const r = index === "handbook_D" ? 2.6 : 1.3;
      ctx.beginPath();
      for (const p of points) {
        if (p.index !== index) continue;
        const x = px(p), y = py(p);
        ctx.moveTo(x + r, y);
        ctx.arc(x, y, r, 0, Math.PI * 2);
      }
      ctx.fill();
    }
    ctx.globalAlpha = 1;
  }, [points, size.w, size.h, theme]);

  useEffect(() => {
    const canvas = over.current;
    if (!canvas || !size.w) return;
    const ratio = window.devicePixelRatio || 1;
    canvas.width = size.w * ratio;
    canvas.height = size.h * ratio;
    const ctx = canvas.getContext("2d");
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    ctx.clearRect(0, 0, size.w, size.h);
    if (!located) return;
    const ink = css("--ink");
    const sx = px(located), sy = py(located);
    ctx.lineWidth = 1.2;
    for (const n of located.neighbours || []) {
      ctx.strokeStyle = ink;
      ctx.globalAlpha = 0.55;
      ctx.beginPath();
      ctx.moveTo(sx, sy);
      ctx.lineTo(px(n), py(n));
      ctx.stroke();
      ctx.globalAlpha = 1;
      ctx.fillStyle = css(KIND[n.index] || "--ink");
      ctx.strokeStyle = ink;
      ctx.beginPath();
      ctx.arc(px(n), py(n), 5, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    }
    ctx.fillStyle = css("--late");
    ctx.strokeStyle = css("--card");
    ctx.lineWidth = 2;
    ctx.beginPath();
    for (let i = 0; i < 10; i++) {
      const radius = i % 2 === 0 ? 13 : 5.5;
      const angle = -Math.PI / 2 + (i * Math.PI) / 5;
      const x = sx + radius * Math.cos(angle), y = sy + radius * Math.sin(angle);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
  }, [located, size.w, size.h, theme]);

  const counts = (points || []).reduce((acc, p) => ((acc[p.index] = (acc[p.index] || 0) + 1), acc), {});
  const near = (located?.neighbours || []).reduce((acc, p) => ((acc[p.index] = (acc[p.index] || 0) + 1), acc), {});
  return (
    <div className="galaxy">
      <div className="galaxy-stage" ref={wrap}>
        <canvas ref={base} style={{ width: "100%", height: "100%" }} aria-hidden="true" />
        <canvas ref={over} className="galaxy-over" style={{ width: "100%", height: "100%" }} role="img" aria-label="Map of text chunks with the question placed among its nearest neighbours" />
        {!points && <div className="galaxy-wait">Loading the chunk map…</div>}
        {points && !located && <div className="galaxy-hint">{busy ? "Placing the question…" : "Ask a question to see where it lands"}</div>}
      </div>
      <ul className="galaxy-legend">
        <li>
          <i className="dot pub" /> Reviews <span className="muted">{(counts.reviews || 0).toLocaleString("en-US")} shown</span>
        </li>
        <li>
          <i className="dot sim2" /> Past tickets <span className="muted">{(counts.conversations || 0).toLocaleString("en-US")}</span>
        </li>
        <li>
          <i className="dot sim" /> Handbook clauses <span className="muted">{counts.handbook_D || 0}</span>
        </li>
        <li>
          <i className="star-mark">★</i> The question
          {located && (
            <span className="muted">
              {" "}
              · nearest 12: {near.reviews || 0} reviews, {near.conversations || 0} tickets, {near.handbook_D || 0} clauses
            </span>
          )}
        </li>
      </ul>
      <p className="galaxy-note muted">A flat picture of 384 dimensions. Nearby dots mean similar text; the real ranking is done in all 384.</p>
    </div>
  );
}
