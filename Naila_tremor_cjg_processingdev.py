
import os
import time
import glob
import toml
import random
# import signal
import struct
import socket
import pyfiglet
import datetime
import pandas as pd
import numpy as np
from numpy.fft import fft, ifft
from termcolor import colored
from pythonosc import udp_client
from tensorflow.keras.models import load_model
from scipy import signal
import matplotlib.pyplot as plt
from scipy.signal import butter,filtfilt
from concurrent.futures import ThreadPoolExecutor


# get_csvsegment_names: All segment names in CSV file (in order), includes both sensors and segments
#   without sensors
def get_csvsegment_names():
  return(['Hips', 'RightUpLeg', 'RightLeg', 'RightFoot',
       'LeftUpLeg', 'LeftLeg', 'LeftFoot', 'Spine', 'Spine1', 'Spine2',
       'Neck', 'Neck1', 'Head', 'RightShoulder', 'RightArm',
       'RightForeArm', 'RightHand', 'RightHandThumb1', 'RightHandThumb2',
       'RightHandThumb3', 'RightInHandIndex', 'RightHandIndex1',
       'RightHandIndex2', 'RightHandIndex3', 'RightInHandMiddle',
       'RightHandMiddle1', 'RightHandMiddle2', 'RightHandMiddle3',
       'RightInHandRing', 'RightHandRing1', 'RightHandRing2',
       'RightHandRing3', 'RightInHandPinky', 'RightHandPinky1',
       'RightHandPinky2', 'RightHandPinky3', 'LeftShoulder', 'LeftArm',
       'LeftForeArm', 'LeftHand', 'LeftHandThumb1', 'LeftHandThumb2',
       'LeftHandThumb3', 'LeftInHandIndex', 'LeftHandIndex1',
       'LeftHandIndex2', 'LeftHandIndex3', 'LeftInHandMiddle',
       'LeftHandMiddle1', 'LeftHandMiddle2', 'LeftHandMiddle3',
       'LeftInHandRing', 'LeftHandRing1', 'LeftHandRing2',
       'LeftHandRing3', 'LeftInHandPinky', 'LeftHandPinky1',
       'LeftHandPinky2', 'LeftHandPinky3'])

# get_segment_idx: Get the segment indices (out of all segments) for CSV and Calc data streaming
#   ie: 'RightArm' is the xth segment in the whole list of segments
def get_segment_idx(segment_select):
  allsegmentnames = get_csvsegment_names()
  idx = [0] * len(segment_select)
  for i in range(len(segment_select)):
    idx[i] = [j for j in range(len(allsegmentnames)) if allsegmentnames[j]==segment_select[i]][0]
  return(idx)

# get_data_ides: Get indices of selected data within each block of 21 values for each segment
#   ie: sensor_gyro has indices 5, 6, and 7 for any 21-length block of data for each segment
def get_data_idx(data_select):
  if isinstance(data_select, str): # handle single inputs in case of string input (non-list)
    data_select = [data_select]
  
  if data_select=='all':
    data_select = ['lost', 'sensor_quat', 'sensor_gyro', 'sensor_accel', 'joint_vel', 'joint_pos', 'bone_quat']
  
  idx = []; app = []
  for d in data_select:
    if d=='lost': v = [0]; a = ['']
    if d=='sensor_quat': v = [1,2,3,4]; a = ['x','y','z','w']
    if d=='sensor_gyro': v = [5,6,7]; a = ['x','y','z']
    if d=='sensor_accel': v = [8,9,10]; a = ['x','y','z']
    if d=='joint_vel': v = [11,12,13]; a = ['x','y','z']
    if d=='joint_pos': v = [14,15,16]; a = ['x','y','z']
    if d=='bone_quat': v = [17,18,19,20]; a = ['x','y','z','w']
    idx = idx + v
    app = app + a
  
  return(idx, app)

# get_segmentdata_idx: Get indices in entire block of data for specific segments and data, note that these
#   indices are different for CSV vs Calc data streaming, where CSV has an index offset of 1 (as below) and
#   Calc data streaming has an index offset of 15 (I think)
def get_segmentdata_idx(segment_select, data_select, calc=False):
  # NSENSORS = len(data_select) # number of sensors
  data_offset = 1 # data offset for direct from csv files
  if calc==True: data_offset = 15 # data offset for calc streaming
  
  idx_segment = get_segment_idx(segment_select) # index of sensor within CSV fields
  idx_data, app_data = get_data_idx(data_select) # index of data fields and appending string
  IDX = 21*np.repeat(idx_segment,len(idx_data)) + np.tile(idx_data, len(idx_segment)) + data_offset # column indices of d
  
  IDX = np.sort(IDX)
  return IDX

def indexer(inc, idx):
  return list(range((idx*inc),((idx+1)*inc)))

# convert xyzw quaternion data wxyz quaternion data (matrix version)
def qto_wxyz_mat(quat):
  return quat[:,[3,0,1,2]]

# compute quaternion conjugate (vector and matrix version)
def qconj_wxyz(quat):
  return quat * np.array([1, -1, -1, -1])

# quaternion multiplication (matrix version)
def qmult_wxyz_mat(q1, q2):
  q1w = q1[:,0]; q1x = q1[:,1]; q1y = q1[:,2]; q1z = q1[:,3]
  q2w = q2[:,0]; q2x = q2[:,1]; q2y = q2[:,2]; q2z = q2[:,3]
  qmul = np.transpose(np.array([q1w * q2w - q1x * q2x - q1y * q2y - q1z * q2z,
                                q1w * q2x + q1x * q2w + q1y * q2z - q1z * q2y,
                                q1w * q2y - q1x * q2z + q1y * q2w + q1z * q2x,
                                q1w * q2z + q1x * q2y - q1y * q2x + q1z * q2w]))
  return qmul

# rotate vectors (rows) in matrix mat by quaternion quat (matrix version)
def qrot_wxyz_mat(quat, mat):
  mat = np.hstack((np.zeros((mat.shape[0],1)), mat)) # add zero to front of vectors
  res = qmult_wxyz_mat(q1=qmult_wxyz_mat(q1=qconj_wxyz(quat), q2=mat), q2=quat)[:,1:] # drop first column
  return res

# convert both gyro and accel global data to sensor data (matrix version)
def convert_global_to_sensor_wxyz_mat(quat, gyro_global, accel_global):
  gyro_sensor = qrot_wxyz_mat(quat=quat, mat=gyro_global)
  accel_sensor = qrot_wxyz_mat(quat=quat, mat=accel_global)
  return gyro_sensor, accel_sensor

def compute_sensordata_mat(X):
  nsensors = int(X.shape[1]/10)
  Y = np.zeros((X.shape[0], 6*nsensors))
  for ss in range(nsensors):
    Xss = X[:,indexer(inc=10, idx=ss)] # quat/gyro/accel data for one sensor
    quat = qto_wxyz_mat( Xss[:,0:4] ) # convert to wxyz from raw data
    gyro_global = Xss[:,4:7] # select gyro data
    accel_global = Xss[:,7:10] # select accel data
    
    gyro_sensor, accel_sensor = convert_global_to_sensor_wxyz_mat(quat=quat, gyro_global=gyro_global, accel_global=accel_global)
    Y[:,indexer(inc=6, idx=ss)] = np.hstack((gyro_sensor, accel_sensor))
  
  return Y


# create_windows: saidul's window function
def create_windows(data, labels, window_size, stride):
  X = []
  y = []
  idx = []
  for i in range(0, len(data)-window_size+1, stride):
    X.append(data[i:i+window_size])
    y.append(labels[i + window_size // 2]) # label based on center of window
    idx.append(i)
  
  return np.array(X), np.array(y), np.array(idx)

# butter_filter: Create butterworth filter (cutoff=cutoff frequency, fs=sampling rate, order=filter order,
#   btype=filter type)
def butter_filter(data, cutoff, fs, order, btype):
  nyq = 0.5 * fs
  normal_cutoff = cutoff / nyq
  b, a = butter(order, normal_cutoff, btype=btype, analog=False)
  y = filtfilt(b, a, data)
  return y


# ----------------------------------------------------------------------------------------
# ----------------------------------------------------------------------------------------
# ----------------------------------------------------------------------------------------
# rough data exploration

datapath = 'C:\\Users\\cgatti\\Documents\\CRITAC\\RDADance\\Data\\Naila_tremor\\' # filepath
# outputfolder = 'trimmed_80_v1_all' # subfolder in datapath to output files

filename = 'big_tremor_003_chr01.csv'
# filename = 'medium_tremor_002_chr01.csv'
# filename = 'small_tremor_001_chr01.csv'
filename = 'parasite_motion_004_chr01.csv'

segment_select = ['RightArm']



# # get all filenames in datapath with classname in filename (<subject>_<class name>_<...>)
# allfiles, framecounts = get_datafileinfo(datapath=datapath, class_names=class_names)

# # if sampling files instead of taking all files
# if len(num_per_class)>0:
  # fdx = []
  # actions = [filename.split('\\')[-1].split('_')[1] for filename in allfiles]
  # for cc in range(len(class_names)):
    # idx = [i for i, j in enumerate(actions) if j==class_names[cc]]
    # if len(idx)<num_per_class[cc]:
      # print('\n !!! Number of data in class %s is less than num_per_class[%s] !!!' % (class_names[cc], class_names[cc]))
      # # return None
    # else:
      # fdx = fdx + list(np.sort(random.sample(idx, num_per_class[cc]))) # sample file indices to keep
  
  # allfiles = [allfiles[ff] for ff in fdx] # take sampled filenames
  # framecounts = [framecounts[ff] for ff in fdx] # take sampled framecounts


# sensor and signal indices
data_select = ['sensor_quat','sensor_gyro','sensor_accel'] # select from: ['lost', 'sensor_quat', 'sensor_gyro', 'sensor_accel', 'joint_vel', 'joint_pos', 'bone_quat']
IDX = get_segmentdata_idx(segment_select=segment_select, data_select=data_select)
NFEATURES = int(6*len(IDX)/10) # use only gyro and accel (drop quat)s
# num_classes = len(class_names)
num_segments = len(segment_select)

df = pd.read_csv(datapath+filename, sep=',', skiprows=1) # read data
Xglobal = np.array(df.iloc[:,IDX]) # select columns
features = compute_sensordata_mat(Xglobal)

imu_accel = features[:,:3]
imu_gyro = features[:,3:]

x = np.sqrt(np.sum(imu_accel**2, axis=1)) # accel magnitude

filter_order = 4
filter_type = 'bandpass'
filter_cutoff = [3,7]

filter_b, filter_a = signal.butter(filter_order, list(np.array(filter_cutoff)/(60/2)), btype=filter_type) # filter coefficients
x = signal.filtfilt(filter_b, filter_a, x, axis=len(x.shape)-2)

plt.plot(np.arange(0,x.shape[0]), x, color='k')
plt.xlabel('Time (s)')
plt.ylabel('IMU magnitude')
plt.show()


sr = 60 # sampling rate

X = fft(x)
N = len(X)
n = np.arange(N)
T = N/sr
freq = n/T 


plt.figure(figsize = (12, 6))
plt.subplot(121)

plt.stem(freq, np.abs(X), 'b', markerfmt=" ", basefmt="-b")
plt.xlabel('Freq (Hz)')
plt.ylabel('FFT Amplitude |X(freq)|')
plt.xlim(0, 30)

plt.subplot(122)
plt.plot(np.arange(0,1,1/x.shape[0]), ifft(X), 'r')
plt.xlabel('Time (s)')
plt.ylabel('Amplitude')
plt.tight_layout()
plt.show()



# window data
nframes = x.shape[0]
window_size = 60
nwindows = nframes - window_size + 1
res = np.zeros(nwindows)
freq_idx = np.arange(4,7) # power at x hz
for i in range(0,nwindows):
  idx = list(range(i, i+window_size))
  X = fft(x[idx])
  freq = np.arange(len(X))/(len(X)/sr)
  # res[i] = np.abs(X)[freq_idx]
  res[i] = sum( np.abs(X)[freq_idx] )


plt.stem(np.arange(window_size-1,nframes), res, 'b', markerfmt=" ", basefmt="-b")
plt.xlabel('Time')
plt.ylabel('FFT')
plt.show()




# ------------------------------------------------------------------------------------
# processing function development...

window_size = 60
filter_order = 6
filter_type = 'bandpass'
filter_cutoff = [4, 7]
# freq_idx = np.arange(4,7) # look at power between these frequencies

filter_b, filter_a = signal.butter(filter_order, list(np.array(filter_cutoff)/(60/2)), btype=filter_type)

# filter signals, take summed fft magnitude
def process_signal_v1(x, filter_b, filter_a, axis=None):
  if axis is None:
    x_mag = np.sqrt(np.sum(x**2, axis=1)) # magnitude
  else:
    x_mag = x[:,axis]
  
  x_filt = signal.filtfilt(filter_b, filter_a, x_mag, axis=len(x_mag.shape)-2)
  x_fft = fft(x_filt)[:30]
  res = sum( np.abs(x_fft) )
  return res

# filter signals, sum magnitude
def process_signal_v2(x, filter_b, filter_a, axis=None):
  if axis is None:
    x_mag = np.sqrt(np.sum(x**2, axis=1)) # magnitude
  else:
    x_mag = x[:,axis]
  
  x_filt = signal.filtfilt(filter_b, filter_a, x_mag, axis=len(x_mag.shape)-2)
  res = sum(np.abs(x_filt))
  return res

# magnitude and phase of specific freq
def process_signal_v3(x, freq_search, axis=None):
  T = 1/60
  N = x.shape[0]
  if axis is None:
    x_mag = np.sqrt(np.sum(x**2, axis=1)) # magnitude
  else:
    x_mag = x[:,axis]
  
  yf = np.fft.fft(x_mag)
  freq = np.fft.fftfreq(x.size, d=T)
  index, = np.where(np.isclose(freq, freq_search, atol=1/(T*N)))
  magnitude = np.abs(yf[index[0]])
  phase = np.angle(yf[index[0]])
  return magnitude, phase



datapath = 'C:\\Users\\cgatti\\Documents\\CRITAC\\RDADance\\Data\\Naila_tremor\\' # filepath
filename = 'big_tremor_003_chr01.csv'
# filename = 'medium_tremor_002_chr01.csv'
# filename = 'small_tremor_001_chr01.csv'
# filename = 'parasite_motion_004_chr01.csv'
freq_search = 5

method = 1

# sensor and signal indices
data_select = ['sensor_quat','sensor_gyro','sensor_accel'] # select from: ['lost', 'sensor_quat', 'sensor_gyro', 'sensor_accel', 'joint_vel', 'joint_pos', 'bone_quat']
IDX = get_segmentdata_idx(segment_select=segment_select, data_select=data_select)
NFEATURES = int(6*len(IDX)/10) # use only gyro and accel (drop quat)s
# num_classes = len(class_names)
num_segments = len(segment_select)

df = pd.read_csv(datapath+filename, sep=',', skiprows=1) # read data
Xglobal = np.array(df.iloc[:,IDX]) # select columns
features = compute_sensordata_mat(Xglobal)

nframes = features.shape[0]
nwindows = nframes - window_size + 1
res = np.zeros(nwindows)
for i in range(0,nwindows):
  idx = list(range(i, i+window_size))
  imu = features[idx,:] # select window of specific size
  
  imu_gyro = imu[:,:3]
  imu_accel = imu[:,3:]
  x = imu_accel
  # x = imu_gyro
  if method==1:
    res[i] = process_signal_v1(x=x, filter_b=filter_b, filter_a=filter_a, axis=None)
  
  if method==2:
    res[i] = process_signal_v2(x=x, filter_b=filter_b, filter_a=filter_a)
  
  if method==3:
    magnitude, phase = process_signal_v3(x=x, freq_search=freq_search, axis=None)
    res[i] = magnitude



plt.figure(figsize = (12, 6))
plt.subplot(121)

plt.plot(features[:,0], 'r')
plt.plot(features[:,1], 'g')
plt.plot(features[:,2], 'b')
plt.ylim(-20,20)

plt.subplot(122)
plt.stem(np.arange(window_size-1,nframes), res, 'b', markerfmt=" ", basefmt="-b")
plt.xlabel('Time')
plt.ylabel('FFT')
plt.show()














