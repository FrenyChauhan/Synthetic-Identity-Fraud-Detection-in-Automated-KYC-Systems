import User from '../models/User.js';
import Kyc from '../models/Kyc.js';
import BiometricSession from '../models/BiometricSession.js';
import { cloudinary } from '../config/cloudinary.js';
import fs from 'fs';
import axios from 'axios';
import { extractAadhaar, extractPan, extractFace, detectFraud, verifyFace, processDocument } from '../services/fastapiService.js';

// @desc    Update personal info (Step 1)
// @route   POST /api/kyc/info
// @access  Private
const updatePersonalInfo = async (req, res) => {
  const { firstName, lastName, dateOfBirth, nationalIdNumber, botResult } = req.body;

  try {
    const user = await User.findById(req.user._id);

    if (user) {
      console.log(`[KYC] Updating personal info for: ${user.email}`);
      user.name = `${firstName} ${lastName}`;
      user.dateOfBirth = dateOfBirth;
      user.nationalIdNumber = nationalIdNumber;
      user.verificationStep = 2; // Move to next step

      if (botResult) {
        console.log(`[KYC] Bot Detection result received: ${botResult.prediction} (Conf: ${botResult.confidence})`);
        user.botDetectionResult = {
          prediction: botResult.prediction,
          confidence: botResult.confidence,
          analyzedAt: new Date()
        };
      }

      const updatedUser = await user.save();
      console.log(`[KYC] Personal info updated successfully.`);

      res.json({
         _id: updatedUser._id,
        name: updatedUser.name,
        email: updatedUser.email,
        kycStatus: updatedUser.kycStatus,
        verificationStep: updatedUser.verificationStep
      });
    } else {
      res.status(404).json({ message: 'User not found' });
    }
  } catch (error) {
    res.status(500).json({ message: error.message });
  }
};

// PII Sanitization helpers for server logs
const maskString = (str, visibleStart = 2, visibleEnd = 2) => {
  if (!str || typeof str !== 'string') return '***';
  if (str.length <= visibleStart + visibleEnd) return '***';
  return `${str.slice(0, visibleStart)}***${str.slice(-visibleEnd)}`;
};

const maskAadhaar = (num) => {
  if (!num) return '****-****-****';
  const clean = String(num).replace(/\s+/g, '');
  if (clean.length >= 4) {
    return `XXXX-XXXX-${clean.slice(-4)}`;
  }
  return 'XXXX-XXXX-XXXX';
};

// Cosine similarity helper for face embedding comparison
const cosineSimilarity = (vecA, vecB) => {
    if (!vecA || !vecB || vecA.length !== vecB.length) return 0;
    let dotProduct = 0;
    let normA = 0;
    let normB = 0;
    for (let i = 0; i < vecA.length; i++) {
        dotProduct += vecA[i] * vecB[i];
        normA += vecA[i] * vecA[i];
        normB += vecB[i] * vecB[i];
    }
    if (normA === 0 || normB === 0) return 0;
    return dotProduct / (Math.sqrt(normA) * Math.sqrt(normB));
};

// @desc    Upload KYC Documents (Step 2)
// @route   POST /api/kyc/upload
// @access  Private
const uploadDocuments = async (req, res) => {
  console.log("Files Upload Request Received");
  let aadhaarLocalPath = null;
  let panLocalPath = null;
  
  // Set headers for streaming response
  res.setHeader('Content-Type', 'application/x-ndjson');
  res.setHeader('Transfer-Encoding', 'chunked');

  try {
    const user = await User.findById(req.user._id);
    if (!user) {
        return res.status(404).json({ message: 'User not found' });
    }

    if (!req.files || !req.files.aadhaar || !req.files.pan) {
        return res.status(400).json({ message: 'Both Aadhaar and PAN files are required' });
    }

    aadhaarLocalPath = req.files.aadhaar[0].path;
    panLocalPath = req.files.pan[0].path;
    
    console.log(`[KYC] Processing documents for user: ${user.name}`);
    console.log(` - Aadhaar Temp: ${aadhaarLocalPath}`);
    console.log(` - PAN Temp:     ${panLocalPath}`);
    
    // Notify start
    res.write(JSON.stringify({ type: 'start', message: 'Processing started' }) + '\n');

    // 1. Upload to Cloudinary (in background/async)
    const uploadPromise = Promise.all([
        cloudinary.uploader.upload(aadhaarLocalPath, { folder: 'deepkyc/aadhaar' }),
        cloudinary.uploader.upload(panLocalPath, { folder: 'deepkyc/pan' })
    ]).then(async ([aadhaarUpload, panUpload]) => {
        // Save URLs
        user.aadhaarUrl = aadhaarUpload.secure_url;
        user.panUrl = panUpload.secure_url;
        await user.save();
        console.log("[KYC] Cloudinary Uploads Complete & User Updated");
        res.write(JSON.stringify({ 
            type: 'upload_complete', 
            aadhaarUrl: user.aadhaarUrl,
            panUrl: user.panUrl 
        }) + '\n');
        return { aadhaarUpload, panUpload };
    });

    // 2. OCR Extraction
    const aadhaarOcrPromise = extractAadhaar(aadhaarLocalPath).then(data => {
        if (data && data.data) {
            if (!data.data.DOB && user.dateOfBirth) {
                const dob = new Date(user.dateOfBirth);
                const day = String(dob.getDate()).padStart(2, '0');
                const month = String(dob.getMonth() + 1).padStart(2, '0');
                const year = dob.getFullYear();
                data.data.DOB = `${day}-${month}-${year}`;
            }
        }
        console.log(`[KYC] Aadhaar OCR Complete: fields found [${Object.keys(data?.data || {}).join(', ')}]`);
        res.write(JSON.stringify({ type: 'ocr_aadhaar', data: data.data }) + '\n');
        return data;
    });
    
    const panOcrPromise = extractPan(panLocalPath).then(data => {
        console.log(`[KYC] PAN OCR Complete: fields found [${Object.keys(data?.data || {}).join(', ')}]`);
        res.write(JSON.stringify({ type: 'ocr_pan', data: data.data }) + '\n');
        return data;
    });

    // 3. Fraud Detection (Using internal Authenticity Engine from Document AI)
    const fraudPromise = aadhaarOcrPromise.then(aadhaarData => {
        const auth = aadhaarData.authenticity || { prediction: 'UNKNOWN', confidence: 0 };
        const fraudData = {
            verdict: auth.prediction === 'REAL' ? 'Real' : 'Fake',
            confidence: (auth.confidence * 100).toFixed(2),
            raw_score: auth.confidence,
            filename: 'aadhaar'
        };
        console.log(`[KYC] Fraud Detection Result:`, JSON.stringify(fraudData));
        res.write(JSON.stringify({ type: 'fraud_check', data: fraudData }) + '\n');
        return fraudData;
    });

    // 4. Face Matching (Cosine Similarity of ArcFace Embeddings generated during OCR)
    const faceMatchPromise = Promise.all([aadhaarOcrPromise, panOcrPromise])
        .then(async ([aadhaarResult, panResult]) => {
             const embA = aadhaarResult?.data?.face?.embedding;
             const embB = panResult?.data?.face?.embedding;
             
             console.log(`[KYC] Face Match check using ArcFace embeddings. EmbA: ${!!embA}, EmbB: ${!!embB}`);
             
             if (embA && embB && embA.length > 0 && embA.length === embB.length) {
                  const similarity = cosineSimilarity(embA, embB);
                  const distance = 1 - similarity;
                  const threshold = 0.68; // ArcFace cosine distance threshold
                  const verified = distance <= threshold;
                  
                  const matchResult = {
                      verified,
                      similarity,
                      distance,
                      threshold,
                      model: "ArcFace"
                  };
                  
                  console.log(`[KYC] Face Match Result (ArcFace Cosine):`, JSON.stringify(matchResult));
                  res.write(JSON.stringify({ type: 'face_match', data: matchResult }) + '\n');
                  return { matchResult };
             }
             
             console.log("[KYC] Face matching failed: Face embeddings not found in document reports.");
             return { matchResult: { verified: false, distance: 1.0, threshold: 0.68, model: "ArcFace" } };
        });

    // Wait for all critical parts to finish to save DB
    const startStep2 = Date.now();
    const [uploads, aadhaarOcr, panOcr, fraudData, faceData] = await Promise.all([
        uploadPromise, 
        aadhaarOcrPromise, 
        panOcrPromise, 
        fraudPromise, 
        faceMatchPromise
    ]);
    const durationStep2 = Date.now() - startStep2;
    console.log(`⏱️ [Step2Processing] Total microservice parallel processing took ${durationStep2}ms`);
    
    // Cross-Validate Information
    const normalizeText = (text) => {
        if (!text) return '';
        return String(text).toLowerCase().replace(/[^a-z0-9]/g, '');
    };

    // Helper to get value from data ignoring case of keys or trying variations
    const getValue = (data, keys) => {
        if (!data) return '';
        for (const key of keys) {
            if (data[key]) return data[key];
        }
        return '';
    };

    const aadharData = aadhaarOcr.data || {};
    const panData = panOcr.data || {};

    const aadharName = getValue(aadharData, ['Name', 'name', 'NAME', 'Aadhaar_Name']);
    const panName = getValue(panData, ['Name', 'name', 'NAME', 'PAN_Name', 'Father Name']); // Father Name sometimes confuses, but keeping Name priority
    
    const aadharDob = getValue(aadharData, ['DOB', 'dob', 'Date of Birth', 'Date_of_Birth', 'Aadhaar_DOB']);
    const panDob = getValue(panData, ['Date_of_Birth', 'DOB', 'dob', 'Date of Birth', 'PAN_DOB']);

    const aadharGender = getValue(aadharData, ['Gender', 'gender', 'Aadhaar_Gender']);
    const panGender = getValue(panData, ['Gender', 'gender', 'PAN_Gender']);

    console.log("--- Cross Check Debug ---");
    console.log(`Aadhaar Name: '${maskString(aadharName)}'`);
    console.log(`PAN Name:     '${maskString(panName)}'`);
    console.log(`Aadhaar DOB:  '${maskString(aadharDob)}'`);
    console.log(`PAN DOB:      '${maskString(panDob)}'`);
    
    const crossMatch = {
        nameMatch: normalizeText(aadharName) === normalizeText(panName),
        dobMatch: normalizeText(aadharDob) === normalizeText(panDob),
        genderMatch: normalizeText(aadharGender) === normalizeText(panGender)
    };

    const profileMatch = {
        nameMatch: normalizeText(user.name) === normalizeText(aadharName) || normalizeText(user.name) === normalizeText(panName),
        dobMatch: normalizeText(user.dateOfBirth?.toISOString().split('T')[0]) === normalizeText(aadharDob) || normalizeText(user.dateOfBirth?.toISOString().split('T')[0]) === normalizeText(panDob)
    };
    
    console.log("[KYC] Cross Match Results:");
    console.log(` - Name Match (Aadhaar/PAN): ${crossMatch.nameMatch}`);
    console.log(` - Profile Name Match: ${profileMatch.nameMatch}`);
    console.log(` - DOB Match: ${crossMatch.dobMatch}`);
    
    // Notify Frontend of Cross Match
    res.write(JSON.stringify({ type: 'cross_match', data: crossMatch }) + '\n');

    // 5. Save to Kyc Model
    await Kyc.deleteMany({ user: user._id });
    const kycEntry = await Kyc.create({
        user: user._id,
        aadhaar: {
            number: aadhaarOcr.data?.Aadhaar_Number || aadhaarOcr.data?.UID,
            name: aadhaarOcr.data?.Name,
            dob: aadhaarOcr.data?.DOB,
            gender: aadhaarOcr.data?.Gender,
            details: aadhaarOcr.data
        },
        aadhaarForgeryDetection: {
            verdict: fraudData.verdict,
            confidence: fraudData.confidence,
            raw_score: fraudData.raw_score,
            filename: fraudData.filename
        },
        pan: {
            number: panOcr.data?.PAN_Number,
            name: panOcr.data?.Name,
            fatherName: panOcr.data?.Father_Name,
            dob: panOcr.data?.Date_of_Birth,
            details: panOcr.data
        },
        faceMatch: {
            isMatch: faceData.matchResult.verified,
            distance: faceData.matchResult.distance,
            threshold: faceData.matchResult.threshold,
            model: faceData.matchResult.model,
            verified: faceData.matchResult.verified
        },
        AadharPanMatch: crossMatch,
        profileMatch: profileMatch,
        status: (fraudData.verdict === 'Real' && faceData.matchResult.verified && profileMatch.nameMatch) ? 'verified' : 'pending' 
    });

    // 6. Update User Status
    user.kycStatus = kycEntry.status; 
    if (kycEntry.status === 'verified') {
        user.verificationStep = 3; // Move to Biometric (Step 3)
    } else {
        user.verificationStep = 2; // Retry or manual
    }
    await user.save();

    // 7. Final Consensus Analysis
    const consensus = {
        identity: {
            aadhaarMatch: crossMatch.nameMatch && crossMatch.dobMatch,
            panMatch: crossMatch.nameMatch && crossMatch.dobMatch,
            overallCrossMatch: crossMatch.nameMatch && crossMatch.dobMatch,
            profileConsistency: profileMatch.nameMatch && profileMatch.dobMatch
        },
        integrity: {
            aadhaarForgery: fraudData.verdict,
            faceMatch: faceData.matchResult.verified,
            faceDistance: faceData.matchResult.distance,
            botDetection: user.botDetectionResult?.prediction || "N/A"
        },
        verdict: (fraudData.verdict === 'Real' && faceData.matchResult.verified && profileMatch.nameMatch) ? 'TRUSTED' : 'SUSPICIOUS'
    };

    console.log("\n" + "="*50);
    console.log("       🏁 FINAL KYC CONSENSUS ANALYSIS 🏁       ");
    console.log("="*50);
    console.log(`👤 User ID: ${user._id}`);
    console.log(`🤖 Bot Detection: ${consensus.integrity.botDetection.toUpperCase()}`);
    console.log("--------------------------------------------------");
    console.log(`📄 Aadhaar Forgery: ${consensus.integrity.aadhaarForgery.toUpperCase()}`);
    console.log(`👥 Face Similarity: ${consensus.integrity.faceMatch ? 'MATCHED' : 'FAILED'} (Dist: ${consensus.integrity.faceDistance?.toFixed(4)})`);
    console.log(`🔗 Data Cross-Match: ${consensus.identity.overallCrossMatch ? 'CONSISTENT' : 'DISCREPANCY DETECTED'}`);
    console.log(`🧩 Profile Sync: ${consensus.identity.profileConsistency ? 'VERIFIED' : 'FAILED'}`);
    console.log("--------------------------------------------------");
    console.log(`🏆 FINAL VERDICT: ${consensus.verdict}`);
    console.log("="*50 + "\n");

    res.write(JSON.stringify({ 
        type: 'complete', 
        kycStatus: user.kycStatus, 
        verificationStep: user.verificationStep,
        consensus
    }) + '\n');
    
    res.end();

  } catch (error) {
    console.error("KYC Upload Error:", error);
    // If headers already sent, we write error chunk
    res.write(JSON.stringify({ type: 'error', message: 'KYC Processing Failed: ' + error.message }) + '\n');
    res.end();
  } finally {
    // Cleanup local files
    try {
        if (aadhaarLocalPath && fs.existsSync(aadhaarLocalPath)) fs.unlinkSync(aadhaarLocalPath);
        if (panLocalPath && fs.existsSync(panLocalPath)) fs.unlinkSync(panLocalPath);
    } catch (e) {
        console.error("File cleanup error:", e);
    }
  }
};


// @desc    Verify Selfie (Step 3)
// @route   POST /api/kyc/biometric
// @access  Private
const verifyBiometric = async (req, res) => {
    try {
        const user = await User.findById(req.user._id);
        if (!user || null == user.aadhaarUrl) {
            return res.status(400).json({ message: 'User or Aadhaar document not found' });
        }
        
        if (!req.file) {
             return res.status(400).json({ message: 'Selfie image is required' });
        }
        
        const selfiePath = req.file.path;
        
        // 1. Get Access to Aadhaar Image (buffer)
        // Since we don't have local file, fetch from Cloudinary
        console.log("Fetching Aadhaar for comparison...", user.aadhaarUrl);
        const aadhaarRes = await axios.get(user.aadhaarUrl, { responseType: 'arraybuffer' });
        const aadhaarBuffer = Buffer.from(aadhaarRes.data);
        
        // 2. Extract Face from Aadhaar Buffer? 
        // Our service `extractFace` expects a FILE PATH.
        // We need to write the temp file or update `extractFace` to handle buffers.
        // For consistency/simplicity, let's write aadhaarBuffer to a temp file.
        const tempAadhaarPath = `./temp_aadhaar_${user._id}.jpg`;
        fs.writeFileSync(tempAadhaarPath, aadhaarBuffer);
        
        // 3. Extract & Verify
        // Extract faces from both
        const [aadhaarFace, selfieFace] = await Promise.all([
            extractFace(tempAadhaarPath),
            extractFace(selfiePath)
        ]);
        
        const verifyStart = Date.now();
        let matchResult = { verified: false };
        if (aadhaarFace && selfieFace) {
             matchResult = await verifyFace(aadhaarFace, selfieFace);
        }
        const verifyDuration = Date.now() - verifyStart;
        console.log(`⏱️ [FaceMatch] Aadhaar-Selfie comparison took ${verifyDuration}ms`);
        
        // Cleanup temp
        if (fs.existsSync(tempAadhaarPath)) fs.unlinkSync(tempAadhaarPath);
        if (fs.existsSync(selfiePath)) fs.unlinkSync(selfiePath);
        
        // Update User if verified
        if (matchResult.verified) {
            user.verificationStep = 4; // Move to Voice/Complete
            // We'll set kycStatus to verified ONLY after consensus in some flows, 
            // but here we follow the current logic.
            user.kycStatus = 'verified'; 
            await user.save();

            // Store in Kyc model too
            await Kyc.findOneAndUpdate(
                { user: user._id },
                { 
                    $set: { 
                        faceMatch: {
                            isMatch: matchResult.verified,
                            distance: matchResult.distance,
                            threshold: matchResult.threshold,
                            model: matchResult.model || 'DeepFace',
                            verified: matchResult.verified
                        }
                    } 
                },
                { upsert: true }
            );
        }
        
        res.json(matchResult);

    } catch (error) {
        console.error("Biometric Error:", error);
        res.status(500).json({ message: error.message });
    }
};

const getKycAnalysis = async (req, res) => {
    try {
        if (!req.user || !req.user._id) {
            return res.status(401).json({ message: 'Not authorized, token required' });
        }
        const user = await User.findById(req.user._id);
        if (!user) return res.status(404).json({ message: 'User not found' });

        // User specifically asked to use Kyc model data
        const kyc = await Kyc.findOne({ user: user._id }).lean();
        if (!kyc) return res.status(404).json({ message: 'KYC data not found for this user' });

        console.log(`[KYC] Analysis requested for user ID: ${user._id}`);

        // Map Kyc model data to the structure the frontend expects
        const analysis = {
            user: {
                name: user.name,
                email: user.email,
                botDetection: user.botDetectionResult
            },
            documents: {
                aadhaar: kyc.aadhaar,
                pan: kyc.pan,
                forgery: kyc.aadhaarForgeryDetection,
                crossMatch: kyc.AadharPanMatch,
                profileMatch: kyc.profileMatch,
                faceMatch: kyc.faceMatch
            },
            biometric: {
                face: kyc.livenessCheck,
                voice: kyc.voiceCheck,
                status: kyc.status === 'verified' ? 'COMPLETED' : 'PENDING'
            },
            finalVerdict: {
                status: user.kycStatus,
                isTrusted: (
                    user.kycStatus === 'verified' && 
                    user.botDetectionResult?.prediction === 'human' &&
                    kyc.aadhaarForgeryDetection?.verdict === 'Real' &&
                    kyc.faceMatch?.isMatch === true
                ) ? 'TRUSTED' : 'SUSPICIOUS'
            }
        };

        res.json(analysis);
    } catch (error) {
        console.error("Analysis Error:", error);
        res.status(500).json({ message: error.message });
    }
};

export { updatePersonalInfo, uploadDocuments, verifyBiometric, getKycAnalysis };
