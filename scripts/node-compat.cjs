// Node 25 removed buffer.SlowBuffer; the target's 2024 jwt deps still read it.
const buffer = require('buffer');
if (!buffer.SlowBuffer) buffer.SlowBuffer = buffer.Buffer;
