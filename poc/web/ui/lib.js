// Preact + htm จากไฟล์ที่เก็บไว้ในเว็บเอง (ไม่พึ่ง CDN) ใช้ได้โดยไม่ต้อง build
import { h, render, Fragment } from "/vendor/preact.js";
import { useState, useEffect, useRef } from "/vendor/hooks.js";
import htm from "/vendor/htm.js";

export const html = htm.bind(h);
export { h, render, Fragment, useState, useEffect, useRef };
