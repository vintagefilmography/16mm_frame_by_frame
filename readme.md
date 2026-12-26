# FRAME BY FRAME SCAN FOR FOR 16 MM FILM   
## Description  
This is the description of a homemade scanner that produces clean scans without any flicker or ghosting issues.  

 <img width="1536" height="1024" alt="Copilot_20260119_111446" src="https://github.com/user-attachments/assets/57405783-a069-4908-9d17-133564b4e475" />
 
Here is an HD video sample produced by the setup:  
https://youtu.be/DKIKSmaFK8o  

# Overview  
There are several makes of 16mm projectors out there that can be used for real time film scanning.  
Since the 16mm film generally has audio, the projector motor must be synched to produce the 24 fps speed  
required for sound. Generally the motors used are synchronous type locked to the AC frequency,  
either 50 or 60 HZ.  
The easiest method of scanning the film on these projectors is to use a global shutter camera and  
set the frame rate to 24 FPS and the results are pretty good and acceptable for most people.  
But this type of setup has one issue that is hard to resolve and that is ghosting.  
The ghosting effect happens during dynamic scenes with moving objects and appears as a duplicate object  
slightly shifted from the original object. This is caused by misaligned frames between the projector and the camera since there is no indication when the frame starts and in some case the camera will grab both frames.  
This is OK for stationary objects but it is an issue for moving scenes.  
There are several scanners that resolved this issue by using camera triggering.  
Either mechanical or optical trigger is used at the start of the frame and tells the  
camera when to take the picture. This way, the camera never grabs two frames at once.  
These scanners generally set the camera in video mode and do not take individual 
frame pictures, but instead they grab the frames from the video stream which results in  
some MPRG compression is the resulting video. Once the images are combined into a video  
another layer of video compression is added on top of the MPEG compression which degrades the  
overall quality of the resulting video.  
The method proposed here sets the rolling shutter camera into picture mode so that   
the compression will be either high quality JPEG or even RAW resulting is better video quality.  
Here are a existing solutions:  
https://github.com/vintagefilmography/trv16_frame_by_frame    
https://www.youtube.com/watch?v=I1iiv6xR5Xc&t=816s  
https://venturaimages.com/products/  
The TRV16 frame by frame is a pretty simple solution but it has a limited resolution at around 800x600 pixels maximum.  
The camera frame rate is set at 48 FPS creating two separate 24 FPS videos. One of the videos is then picked as the output and is ghosting free.  
The Moviestuff products are no longer available and although some used units may still be available  
they are of questionable quality and there is no support at all.  
The Venturaimages products are very good quality but very expensive. 
So, one possible good solution is to do your own high quality scanner.  You can save quite a bit of money this way  
and the results are excellent and the cost is pretty reasonable.  

## 1. Objective and overall workflow
The goal is to digitize motion-picture film as a high-resolution, frame-by-frame image sequence and combine it with sound recorded during a separate normal-speed projection pass.

- **High-resolution pass:** Run modified CL16 projector slowly (target **6 film frames per second**). Use an optical cam trigger to capture one clean image for each stationary film frame with a Raspberry Pi HQ Camera.
- **Reference pass:** Run TRV16 projector and capture a lower-resolution video **with its already-synchronized soundtrack**. This camera is not frame synchronized to the film mechanism; its reference frames may occasionally include mixed/overlaid film frames with ghosting.
- **Computer reconstruction:** Combine the two videos and create a high resolution video without ghosting with the audio from the lo rez video.

## 2. Scanners used
Two projectors are needed. For the first low resolution pass with audio an Elmo TRV16 can be used or any other 16mm   
scanner with audio capability.  
For the high resolution frame-by-frame pass this project uses an Elmo CL16 scanner with teh following modifications:   

- Removed 3 blade shutter wheel.
- Use the following LED light https://www.amazon.com/dp/B07YSF3X8K
- Custom mounting for teh=he light
- HQ RPI camera https://www.amazon.com/dp/B0D3WYQF2Q rolling shutter camera used in picture mode
- RPI 4
- SD card https://www.amazon.com/dp/B09X7DMBVF
- Custom trigger board that gets wired into the RPI
- Custom motor and controller
<img width="688" height="437" alt="motor_wiring" src="https://github.com/user-attachments/assets/1b8d701e-2c1a-417c-9dfd-1db6f46d10b6" />



## 3. Raspberry Pi camera, optical input, and wiring

**Hardware:** Raspberry Pi 4; Raspberry Pi HQ Camera using Sony **IMX477**; optical interrupter board associated with the projector cam; microSD local storage; live HDMI/Qt camera preview.

### Trigger wiring (3.3 V only)

| Trigger-board pin | Raspberry Pi | Purpose |
|---|---|---|
| J9 — VCC | Physical pin 1, **3.3 V** | Sensor supply |
| J10 — GND | Physical pin 6, GND | Shared ground |
| J4 — output | Physical pin 15, **BCM GPIO22** | Frame trigger |

GPIO22 used for trigger input.


## 4. Camera capture design and controls
Refer to the projector_capture_summary.md file included in this repo for the details on how to set up the RPI   
camera software.

## 5. Reconstructing high-resolution video from frame scans
Refer to the POSTPROCESS.md file for instructions on how to reconstruct the high quality video.  
The file was generated by Claude Code and still needs some touchup. 
Work in progress...  



