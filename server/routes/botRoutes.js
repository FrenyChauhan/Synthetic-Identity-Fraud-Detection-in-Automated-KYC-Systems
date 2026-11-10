import express from 'express';
import { protect } from '../middleware/authMiddleware.js';
import { analyzeBehavior } from '../controllers/botController.js';

const router = express.Router();

router.post('/analyze', protect, analyzeBehavior);

export default router;
