
"""Boucle capteur-moteur et interface Tkinter du projet Piece-Of-Mind.

Ce programme recoit les donnees de mouvement Calc via UDP, conserve une
fenetre glissante de trames, transforme les mesures en referentiel du
capteur, puis pilote:

* un moteur Arduino pour le retour haptique;
* un client OSC pour communiquer avec Max/MSP;
* une sequence video avec audio lorsque certaines conditions sont reunies.

Les adaptations locales (adresse IP, port UDP, chemin video, capteur et
port serie) se trouvent dans les sections SETTINGS et CONFIGURATION.
"""

import struct
import socket
import select
import time
import pandas as pd
import numpy as np
import argparse
from pythonosc import udp_client
from scipy import signal
import tkinter as tk
from tkinter import messagebox
from tkinter import *
from numpy.fft import fft
from collections import deque
import matplotlib.pyplot as plt
import cv2
from moviepy import VideoFileClip
import pygame
import serial
from ArduinoControl import ArduinoControl


# ---------------------------------------------------------------------------
# Selection des colonnes Calc/Csv
# ---------------------------------------------------------------------------

def get_segmentdata_idx_multi(sensor_select, calc=False):
  """Renvoie les indices des mesures pour plusieurs capteurs selectionnes.

  Les flux Calc exposent les donnees par blocs de 21 valeurs par segment.
  Cette fonction selectionne les quaternion, gyroscope et accelerometre.
  """
  data_select = ['sensor_quat','sensor_gyro','sensor_accel']
  
  IDX_multi = np.array([], dtype=int) # column indices for multiple artists
  
  IDX_multi=np.concatenate((IDX_multi, get_segmentdata_idx(segment_select=sensor_select, data_select=data_select, sort=False, calc=True)))
  
  return IDX_multi

# get_segmentdata_idx: Get indices in entire block of data for specific segments and data, note that these
#   indices are different for CSV vs Calc data streaming, where CSV has an index offset of 1 (as below) and
#   Calc data streaming has an index offset of 15 (I think)
def get_segmentdata_idx(segment_select, data_select, sort=False, calc=True):
  """Calcule les indices absolus des champs demandes dans le flux."""
  sort=sort 
  data_offset = 1 # data offset for direct from csv files
  if calc==True: data_offset = 15 # data offset for calc streaming
  
  idx_segment = get_segment_idx(segment_select) # index of sensor within CSV fields
  idx_data, app_data = get_data_idx(data_select) # index of data fields and appending string
  IDX = 21*np.repeat(idx_segment,len(idx_data)) + np.tile(idx_data, len(idx_segment)) + data_offset # column indices of d
  
  IDX = np.sort(IDX)
  return IDX

  # IDX=np.array([], dtype=int)
  # for segment in segment_select : 
  #   # NSENSORS = len(data_select) # number of sensors
  #   idx_segment_artist = get_segment_idx(segment) # index of sensor within CSV fields
    
  #   idx_data, app_data = get_data_idx(data_select) # index of data fields and appending string
  #   ID = 21*np.repeat(idx_segment_artist,len(idx_data)) + np.tile(idx_data, len(idx_segment_artist)) + data_offset # column indices of d
  #   ID = np.sort(ID)


  #   IDX=np.concatenate((IDX, ID))

  # return IDX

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
  """Retourne les indices locaux d'un type de donnee dans chaque bloc."""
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


# ---------------------------------------------------------------------------
# Conversion quaternion et changement de referentiel
# ---------------------------------------------------------------------------

def qto_wxyz_mat(quat):
  """Reordonne une liste ou matrice de quaternions xyzw vers wxyz."""
  return quat[[3,0,1,2]]

# compute quaternion conjugate (vector and matrix version)
def qconj_wxyz(quat):
  return quat * np.array([1, -1, -1, -1])

# quaternion multiplication (matrix version)
def qmult_wxyz_mat(q1, q2):
  q1w = q1[0]; q1x = q1[1]; q1y = q1[2]; q1z = q1[3]
  q2w = q2[0]; q2x = q2[1]; q2y = q2[2]; q2z = q2[3]
  qmul = np.transpose(np.array([q1w * q2w - q1x * q2x - q1y * q2y - q1z * q2z,
                                q1w * q2x + q1x * q2w + q1y * q2z - q1z * q2y,
                                q1w * q2y - q1x * q2z + q1y * q2w + q1z * q2x,
                                q1w * q2z + q1x * q2y - q1y * q2x + q1z * q2w]))
  return qmul

# rotate vectors (rows) in matrix mat by quaternion quat (matrix version)
def qrot_wxyz_mat(quat, mat):
  mat = np.hstack((np.zeros((mat.shape[0])), mat)) # add zero to front of vectors
  res = qmult_wxyz_mat(q1=qmult_wxyz_mat(q1=qconj_wxyz(quat), q2=mat), q2=quat)[1:] # drop first column
  return res

# convert both gyro and accel global data to sensor data (matrix version)
# convert xyzw quaternion data wxyz quaternion data (vector version)
def qto_wxyz(quat):
  return quat[[3,0,1,2]]

# rotate vectors (rows) in matrix mat by quaternion quat (vector version)
def qrot_wxyz(quat, vec):
  res = qmult_wxyz(q1=qmult_wxyz(q1=qconj_wxyz(quat), q2=np.append([0], vec)), q2=quat)[1:]
  return res

def convert_global_to_sensor_wxyz(quat, gyro_global, accel_global):
  quat = qto_wxyz(quat=quat) # conver to to wxyz format
  gyro_sensor = qrot_wxyz(quat=quat, vec=gyro_global)
  accel_sensor = qrot_wxyz(quat=quat, vec=accel_global)
  return gyro_sensor, accel_sensor

# quaternion multiplication (vector version)
def qmult_wxyz(q1, q2):
  q1w, q1x, q1y, q1z = q1
  q2w, q2x, q2y, q2z = q2
  qmul = np.array([q1w * q2w - q1x * q2x - q1y * q2y - q1z * q2z,
                                q1w * q2x + q1x * q2w + q1y * q2z - q1z * q2y,
                                q1w * q2y - q1x * q2z + q1y * q2w + q1z * q2x,
                                q1w * q2z + q1x * q2y - q1y * q2x + q1z * q2w])
  return qmul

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
  """Transforme gyro et accelerometre du repere global vers le repere capteur."""
  gyro_sensor = qrot_wxyz_mat(quat=quat, mat=gyro_global)
  accel_sensor = qrot_wxyz_mat(quat=quat, mat=accel_global)
  return gyro_sensor, accel_sensor

def compute_sensordata_mat(X):
  """Convertit les blocs xyzw/gyro/accel de tous les capteurs.

  Chaque capteur occupe 10 colonnes: 4 pour le quaternion, 3 pour le
  gyroscope et 3 pour l'accelerometre. La sortie contient 6 colonnes par
  capteur: gyro puis acceleration, exprimes dans le referentiel du capteur.
  """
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

def get_rotation_matrix_1(x, y, z, w):
    w2 = w*w
    x2 = x*x
    y2 = y*y
    z2 = z*z
    r11 = w2 + x2 - y2 - z2
    r12 = 2 * (x*y - w*z)
    r13 = 2 * (w*y + x*z)
    r21 = 2 * (x*y + w*z)
    r22 = w2 - x2 + y2 - z2
    r23 = 2 * (y*z - w*x)
    r31 = 2 * (x*z - w*y)
    r32 = 2 * (y*z + w*x)
    r33 = w2 - x2 - y2 + z2
    return np.array([
        [r11, r12, r13],
        [r21, r22, r23],
        [r31, r32, r33]
    ])
   
def get_segment_idx_1(segment_select):
    allsegmentnames =get_csvsegment_names()
    idx = [j for j in range(len(allsegmentnames)) if allsegmentnames[j]==segment_select[0]]
    return(idx)
  
def get_segmentdata_idx_cjg(segment_select, data_select):
    # NSENSORS = len(data_select) # number of sensors
    idx_segment = get_segment_idx_1(segment_select) # index of sensor within CSV fields
    idx_data, app_data = get_data_idx(data_select) # index of data fields and appending string
    IDX = 21*np.repeat(idx_segment,len(idx_data)) + np.tile(idx_data, len(idx_segment)) + 15# column indices of d
    IDX = np.sort(IDX)
    print(f'IDX {IDX}')
    return IDX

def indexer(inc, idx):    
  return list(range((idx*inc),((idx+1)*inc)))

def process_signal_v1(x, filter_b, filter_a):
  """Calcule une energie spectrale sur les premieres 30 composantes FFT."""
  x_mag = np.sqrt(np.sum(x**2, axis=1)) # accel magnitude
  x_filt = signal.filtfilt(filter_b, filter_a, x_mag, axis=len(x_mag.shape)-2)
  x_fft = fft(x_filt)[:30]
  res = sum( np.abs(x_fft) )
  return res

def process_signal_v2(x, filter_b, filter_a):
  """Calcule l'intensite totale du signal filtre."""
  x_mag = np.sqrt(np.sum(x**2, axis=1)) # accel magnitude

  x_filt = signal.filtfilt(filter_b, filter_a, x_mag, axis=len(x_mag.shape)-2)

  res = sum(np.abs(x_filt))

  return res
 
def orientation_check(sig):
  """Associe une mesure d'activite a une intensite et une frequence haptique."""
  print("Handstand")
  if sig>10:
    Intensity=5000
    Frequency=7.5
    print('VeryHigh')

  elif sig>1 and sig<10:
    Intensity=5000
    Frequency=7.5
    print('High')

  elif sig>0.6 and sig<1:
    Intensity=1250
    Frequency=5
    print('Medium')

  elif sig>0.2 and sig<0.6:
    Intensity=500
    Frequency=2
    print('Low')

  elif sig>0.05 and sig<0.2:
    Intensity=200
    Frequency=1
    print('very low')

  elif sig<0.05:
    Intensity=0
    Frequency=0
    print('No motion')

  return Intensity,Frequency


class MaxConnection :
    """Petite interface OSC vers la piste /trigger de Max/MSP."""
    def __init__(self):
        pass

    def sendClassMax(trigger):
        """Envoie une valeur de declenchement sur le client OSC global."""
        #print("sended bro")
        client.send_message("/trigger", trigger)    

class RealTimeMovingAverage:
    """Maintient une moyenne glissante bornée sur les mesures recentes."""
    def __init__(self, window_size):
        self.window_size = window_size
        self.buffer = deque(maxlen=window_size)
        self.sum = 0.0

    def update(self, new_value):
        if len(self.buffer) == self.window_size:
            self.sum -= self.buffer.popleft()   # Retire l'ancienne valeur de la somme
        self.buffer.append(new_value)
        self.sum += new_value
        return self.sum / len(self.buffer)       

class App : 
    """Interface principale: reception UDP, analyse, moteur et video."""

    def __init__(self,root):
        """Construit les controles Tkinter et initialise les buffers de mesure."""
        self.root = root
        self.root.title("Signal trimming")
        #self.root.state('zoomed')
        self.root.configure(bg="lavender")
        #self.root.attributes("-zoomed", True)

        # Frame textbox -----------------
        # Create a Frame to hold the trimming variable  
        self.trimming_variable_frame_2 = tk.Frame(self.root, borderwidth=2,bg="lavender")
        self.trimming_variable_frame_2.pack(side=TOP,pady=10)

        # Add the label 
        self.l=Label(self.trimming_variable_frame_2,text='Intensity',bg="lavender").grid(row=0, column=0)
        # Textbox
        self.Intensity_txt = Entry(self.trimming_variable_frame_2)
        self.Intensity_txt.grid(row=1, column=0)
        self.Intensity_txt.insert(0,"2500") # 0 - 5000

        # Add the label 
        self.l=Label(self.trimming_variable_frame_2,text='Frequency',bg="lavender").grid(row=0, column=1)
        # Textbox
        self.Frequency_txt = Entry(self.trimming_variable_frame_2)
        self.Frequency_txt.grid(row=1, column=1)
        self.Frequency_txt.insert(0,"5") # 1 - 1000


        # Create a list for the window method selection 
        self.window_option = ['PN','Manual','Frequency-Manual','Intensity-Manual','Sin','Incremental']
        # Variable to save the window method
        self.selected_window = tk.StringVar()
        self.selected_window.set(self.window_option[0])  # Valeur par défaut


        # Create the list 
        self.window_menu = tk.OptionMenu(self.trimming_variable_frame_2, self.selected_window, *self.window_option)
        self.window_menu.config(bg='bisque')
        self.window_menu.grid(row=3, column=0,pady=5)

        # Add a button to pfind the peak
        self.peak_button = tk.Button(self.trimming_variable_frame_2, text="Send", command=self.toggle_update,bg='pale green')
        self.peak_button.grid(row=2, column=0,pady=5)

        self.plot_button=tk.Button(self.trimming_variable_frame_2, text="plot", command=self.plot,bg='pale green')
        self.plot_button.grid(row=4, column=0,pady=5)

        self.trig_button=tk.Button(self.trimming_variable_frame_2, text="plot", command=self.Trig,bg='red')
        self.trig_button.grid(row=5, column=0,pady=5)

        self.motor = ArduinoControl()
        self.motor_running = False
        self.motor_start_after = None
        self.last_motor_trigger = float("-inf")
        self.handstand_block_until = float("-inf")
        self.was_handstanding = False
        self.playing = False
        self.stop_playback = False
        self.HANDSTAND_BLOCK_S = 15  # trigger blocking after entering a handstand (to be confirmed)
        self.motor_button = tk.Button(self.trimming_variable_frame_2, text="Trigger moteur",
                                      command=self.toggle_motor, bg='pale green')
        self.motor_button.grid(row=5, column=1, pady=5)
        self.root.protocol("WM_DELETE_WINDOW", self.close)


        # Create a list for the window method selection 
        self.sensor_option = ['RightForeArm','LeftForeArm','RightArm','LeftArm']
        # Variable to save the window method
        self.selected_sensor = tk.StringVar()
        self.selected_sensor.set(self.sensor_option[0])  # Valeur par défaut

        
        # Create the list 
        self.sensor_menu = tk.OptionMenu(self.trimming_variable_frame_2, self.selected_sensor, *self.sensor_option)
        self.sensor_menu.config(bg='bisque')
        self.sensor_menu.grid(row=6, column=0,pady=5)

        # Frame to hold the sliders vertically
        self.sliders_frame = tk.Frame(self.root,bg="lavender")
        #self.sliders_frame.grid(row=5, column=0)
        self.sliders_frame.pack(pady=10)

        self.sliders = []
        self.threshold_values = []

        slider=tk.Scale(self.sliders_frame, from_=0, to=1, resolution=0.01, 
                        orient="horizontal", length=300, label='threshold',bg="lavender")
          
        slider.grid(row=0, column=0, padx=10, pady=5) 
        self.sliders.append(slider)
        self.threshold_values.append(tk.DoubleVar(value=0.2))
        slider.config(variable=self.threshold_values)                


        # # Create Start/Stop button for updating the graph
        # self.update_button = tk.Button(self.trimming_variable_frame_2, text="Start Updates", command=self.toggle_update)
        # self.update_button.grid(row=4, column=0)

        # State variable to control updating
        self.is_updating = False

        self.window_size=30
        self.step_size=15

        self.f=0
        self.Int_inc=100
        self.Frequ_inc=0.1
        self.Int_step=50
        self.Freq_step=0.03

        
        self.buffer_size = self.window_size + self.step_size  # total size for circular buffer
        self.data_buffer = np.zeros((self.buffer_size, number_of_feature)) # (total buffer nframes x data columns) ie, each row is a frame
        self.window = np.zeros((window_size, number_of_feature)) # (window_size x 10*nsensors) global frame with quat/gyro/accel for all sensors
        self.features = np.zeros((window_size, number_of_feature)) # (window_size x 6*nsensors) this is fed into model after sensor-reference frame transform
        self.current_index = 0; self.data_count = 0; self.step = 0; self.window_start = 0
        print('Window size:  %4d samples' % window_size)
        print('\n')

        self.TRIG=FALSE


        # Pour stocker les moyennes glissantes
        self.avg_history = []

    def toggle_motor(self):
        try:
            if self.motor_running:
                self.motor.stop()
                self.motor_running = False
                self.motor_button.config(text="Trigger moteur", bg='pale green')
                self.last_motor_trigger = time.monotonic()
            elif self.motor.arduino is None:
                self.motor.connect()
                self.motor_button.config(state=tk.DISABLED, text="Connexion Arduino...")
                self.motor_start_after = self.root.after(2000, self.start_motor)
                self.last_motor_trigger = time.monotonic()
            elif self.motor_start_after is not None:
                return False
            else:
                return self.start_motor()
        except (serial.SerialException, OSError) as exc:
            messagebox.showerror("Arduino", f"Erreur de communication : {exc}")
            return False
        return True

    def start_motor(self):
        self.motor_start_after = None
        self.motor_button.config(state=tk.NORMAL, text="Trigger moteur")
        try:
            self.motor.start()
        except (serial.SerialException, OSError) as exc:
            messagebox.showerror("Arduino", f"Impossible de démarrer le moteur : {exc}")
            return False
        self.motor_running = True
        self.motor_button.config(text="Arrêter moteur", bg='red')
        self.last_motor_trigger = time.monotonic()
        return True

    def stop_motor_for_motion(self):
        if self.motor_start_after is not None:
            self.root.after_cancel(self.motor_start_after)
            self.motor_start_after = None
            self.motor_button.config(state=tk.NORMAL, text="Trigger moteur", bg='pale green')
            self.last_motor_trigger = time.monotonic()
        elif self.motor_running:
            self.toggle_motor()

    def trigger_motor_for_motion(self):
        if time.monotonic() - self.last_motor_trigger >= 2:
            self.toggle_motor()

    def close(self):
        if self.motor_start_after is not None:
            self.root.after_cancel(self.motor_start_after)
        try:
            self.motor.close()
        except (serial.SerialException, OSError) as exc:
            messagebox.showerror("Arduino", f"Impossible d'arrêter le moteur : {exc}")
        self.root.destroy()

    def toggle_update(self):
        """Toggle the updating state.""" 

        if self.is_updating:
            self.is_updating = False

        else:
            self.is_updating = True
            self.send()
            
    def send(self):
      """Lit une trame UDP, extrait la fenetre courante et declenche le retour.

      Cette methode est planifiee periodiquement avec root.after(). Pendant la
      lecture video, elle reste a la charge de Trig() afin d'eviter deux boucles
      paralleles.
      """
      Intensity=int(self.Intensity_txt.get())
      Frequency=int(self.Frequency_txt.get())
      
      window_method=self.selected_window.get()
      # select_sens=[]
      # select_sens=select_sens.append(self.selected_sensor.get())
      # print(select_sens)
      



      # IDX = get_segmentdata_idx_cjg(segment_select=self.selected_sensor.get(),
      #               data_select=['sensor_quat','sensor_gyro','sensor_accel'])
      # print(f'IDX:{IDX}')
      # print()

      # number_of_feature=len(IDX)
      data_list=np.zeros(number_of_feature)

      #print(f'method {window_method}')
          
      """Update the graph if updates are enabled."""
      if not self.is_updating:
          return
      
      # receiver from my csv streamer
      if not select.select([recvd_sock], [], [], 0)[0]:
          if not self.playing:
              self.root.after(10, self.send)
          return
      data,addr = recvd_sock.recvfrom(2**14)
      # print(data)
      n = int(len(data)/4)


      # USE THIS FOR RECIEVING FROM CALC!!!!!
      data2 = struct.unpack(str(n)+'f', data) # same as little endian float conversion
      # USE THIS FOR RECIEVING FROM CSV CLIENT SENDER!!!!!
      #data2 = np.array(data.decode().split('data ')[1].split(' '), dtype=float) # keep IDX only, IDX has 15 element offset
    
      if self.selected_sensor.get()=='RightForeArm':
        IDX=[331,332,333, 334, 335, 336, 337, 338, 339 ,340]
      if self.selected_sensor.get()=='LeftForeArm':
        IDX=[814 ,815, 816, 817, 818 ,819, 820, 821, 822 ,823]
      if self.selected_sensor.get()=='RightArm':
        IDX=[310, 311, 312 ,313, 314, 315, 316, 317, 318, 319]
      if self.selected_sensor.get()=='LeftArm':
        IDX=[793, 794 ,795, 796, 797, 798, 799, 800, 801 ,802]

      n=0
      for i in IDX:
          data_list[n]=data2[i] # Add the new value on the buffer
          n=n+1


      self.data_buffer[self.current_index,:] = data_list
      self.current_index = (self.current_index + 1) % self.buffer_size # print('current_index: ' + str(current_index))
      self.data_count = min(self.data_count + 1, self.buffer_size) # ****can remove if if statement below commented
      self.step = (self.step + 1) % self.step_size # adjust step index
      
      # if enough data for one window (this can be removed probably)
      if self.data_count >= window_size:
          if (self.step % self.step_size)==0: # if window should be evaluated
              j = 0
              for i in list(range(self.window_start, self.window_start+window_size)):
                  # window[j,:] = data_buffer[i % buffer_size,:]
                  self.window[j,:] = self.data_buffer[i % self.buffer_size,] # ***not sure if this will work to take IDX here
                  j = j + 1
                  
                  self.window_start = self.window_start + self.step_size # ***this isn't in Pierre's code!!!
                  self.window_start = self.window_start % self.buffer_size # ***this isn't in Pierre's code!!!

                  #print('send')

              # preprocessing and eval model
              features = compute_sensordata_mat(self.window)
              gyro_sensor=features[:,0:3]
              accel_sensor=features[:,3:6]


              stop_motor = False
              for row in gyro_sensor: 
                row=sum(abs(row)) # row est de forme (3,)
                a = moving_avg.update(row)
                self.avg_history.append(a) 
                if a > 5:
                  stop_motor = True
                #print(f'shape de a : {a.shape}')
                #print(f'a : {a}')

              if stop_motor:
                self.stop_motor_for_motion()
                if self.playing:
                  self.stop_playback = True

              sig=process_signal_v1(x=gyro_sensor, filter_b=filter_b, filter_a=filter_a)
              #print(sig)

              data_list=np.zeros((number_of_feature))

              RR = get_rotation_matrix_1(self.window[0,0], self.window[0,1], self.window[0,2], self.window[0,3])
              print(RR[1,0])
              
              if abs(RR[1,0])>0.95:
                print('Handstanding')
                if not self.was_handstanding:
                  self.handstand_block_until = time.monotonic() + self.HANDSTAND_BLOCK_S
                self.was_handstanding = True

                if window_method=='PN':
        
                  Intensity,Frequency=orientation_check(sig)
                  data_list=np.zeros((number_of_feature))

                elif window_method=='Manual':
                  #print('Manual')
                  Intensity=int(self.Intensity_txt.get())
                  Frequency=int(self.Frequency_txt.get())

                elif window_method=='Incremental':

                  print('Incremental')
                  Frequency=self.Frequ_inc
                  Intensity=self.Int_inc

                  self.Frequ_inc=self.Frequ_inc+self.Freq_step
                  self.Int_inc=self.Int_inc+self.Int_step

                elif window_method=='Sin':
                  print('Sin')
                  Intensity = int(self.Intensity_txt.get())
                  freq_input = float(self.Frequency_txt.get())  # Fréquence réelle du sinus (en Hz ou unité arbitraire)
                  Frequency = np.sin(2 * np.pi * freq_input * self.f)
                  print(f'Frequency : {Frequency:.2f}')
                  Frequency_scaled = ((Frequency + 1) / 2) * (freq_input - 1) + 1  # Echelle [1, 10]
                  Frequency2 = np.sin(3 * np.pi * freq_input * self.f)
                  #print(f'Frequency : {Frequency:.2f}')
                  Frequency_scaled2 = ((Frequency2 + 1) / 2) * (freq_input - 1) + 1  # Echelle [1, 10]
                  print(f'Frequency_scaled : {Frequency_scaled:.2f}')
                  print(f'Frequency_scaled : {Frequency_scaled2:.2f}')

                  self.f=self.f+0.01
                  print(f'f : {self.f}')

                elif window_method=='Intensity-Manual':
                  print('Intensity-Manual')
                  Intensity=int(self.Intensity_txt.get())

                elif window_method=='Frequency-Manual':
                  print('Frequency-Manual')
                  Frequency=int(self.Frequency_txt.get())

                else :
                    Intensity=0
                    Frequency=0

                Message=f"i={Intensity}".encode('utf-8')
                #sock.sendto(Message, (UDP_IP, UDP_PORT))

                Message=f"f={Frequency}".encode('utf-8')
                #sock.sendto(Message, (UDP_IP, UDP_PORT))
              
                # If you want to use another M5 controler 
                # Message=f"i={Intensity}".encode('utf-8')
                # #print(Message)
                # sock.sendto(Message, (UDP_IP2, UDP_PORT2))

                # Message=f"f={Frequency_scaled2}".encode('utf-8')
                # #print(Message)
                # sock.sendto(Message, (UDP_IP2, UDP_PORT2))

                print(f'a : {a}')
                print('                  ')
                print(f'threshold : {self.threshold_values[0].get()}')
                print('                  ')
                print('                  ')
                print('                  ')
                print('                  ')
                print(' - - - - - - - - -')
                print('                  ')
                print('                  ')

                if (not stop_motor and not self.playing
                        and time.monotonic() >= self.handstand_block_until
                        and a>self.threshold_values[0].get()):
                  if a<1.5:
                    
                    self.trigger_motor_for_motion()
                    self.Trig()


                    # MaxConnection.sendClassMax('1')  # Send the classifiaction to Max Msp
                    # self.TRIG=TRUE
              else:
                 print('Not Handstanding')
                 self.was_handstanding = False



      # While the video plays, Trig() drives send() itself; don't spawn a second loop
      if not self.playing:
        self.root.after(1,self.send)

      # except KeyboardInterrupt:
      #   print('Stop Ready to send again')
      #   pass

    def Trig(self):
      """Envoie l'ordre OSC puis lance ou arrête la séquence vidéo/audio."""
      if not self.TRIG :
        MaxConnection.sendClassMax('1')  # Send the classifiaction to Max Msp
        
        import tempfile
        import time
        
        # Ouvre la vidéo avec moviepy (pour l'audio) + OpenCV (pour la vidéo)
        video_path = r"C:\Users\pschmidt\Documents\CRITAC_pschmidt\Naila\Tremblements subtitles version 2.mp4"
        clip = VideoFileClip(video_path)
        
        # Extrait l'audio et le sauvegarde temporairement
        temp_audio = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        temp_audio_path = temp_audio.name
        temp_audio.close()
        
        clip.audio.write_audiofile(temp_audio_path)
        
        # Initialise pygame pour jouer l'audio
        pygame.mixer.init()
        pygame.mixer.music.load(temp_audio_path)
        
        # Ouvre la vidéo avec OpenCV
        cap = cv2.VideoCapture(video_path)
        fps = cap.get(cv2.CAP_PROP_FPS)
        frame_delay = int(1000 / fps) if fps > 0 else 25

        # Crée une fenêtre plein écran
        cv2.namedWindow("Video", cv2.WND_PROP_FULLSCREEN)
        cv2.setWindowProperty("Video", cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)

        # Lance l'audio
        pygame.mixer.music.play()
        time.sleep(0.1)  # Petit délai pour laisser l'audio démarrer
        
        # Enregistre le temps de démarrage
        start_time = time.time()
        frame_number = 0
        self.playing = True
        self.stop_playback = False

        # Lecture image par image synchronisée avec l'audio
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break

            # Keep processing sensor data so a motion can stop video and sound
            self.send()
            if self.stop_playback:
                break
            
            # Calcule le temps théorique du frame
            theoretical_time = frame_number / fps
            current_time = time.time() - start_time
            
            # Ajuste le délai si la vidéo n'est pas synchronisée
            time_diff = theoretical_time - current_time
            if time_diff > 0:
                adjusted_delay = max(1, int((time_diff + frame_delay/1000) * 1000))
            else:
                adjusted_delay = max(1, frame_delay - int(abs(time_diff) * 1000))
            
            cv2.imshow("Video", frame)
            
            # Quitter avec la touche 'q'
            if cv2.waitKey(adjusted_delay) & 0xFF == ord('q'):
                break
            
            frame_number += 1

        self.playing = False
        self.stop_playback = False
        cap.release()
        cv2.destroyAllWindows()
        pygame.mixer.music.stop()
        pygame.mixer.quit()
        clip.close()
        
        # Nettoie le fichier audio temporaire
        import os
        os.remove(temp_audio_path)
        
        self.TRIG = True

      else : 
         MaxConnection.sendClassMax('0')  # Send the classifiaction to Max Msp
         self.TRIG=FALSE

    def plot(self):
      """Affiche l'historique de la moyenne glissante puis remet l'historique à zéro."""
      # Convertir en tableau numpy pour pouvoir tracer
      self.avg_history = np.array(self.avg_history)  

      # Tracer les 3 composantes de la moyenne
      plt.figure(figsize=(10, 5))
      plt.plot(self.avg_history[:], label='X')
      plt.title("Évolution de la moyenne glissante (X, Y, Z)")
      plt.xlabel("Temps (itérations)")
      plt.ylabel("Valeur moyenne")
      plt.legend()
      plt.grid(True)
      plt.tight_layout()
      plt.show()


      # Pour stocker les moyennes glissantes
      self.avg_history = []




# ---------------------------------------------------------------------------
# SETTINGS - reception Calc, OSC et reseau UDP
# ---------------------------------------------------------------------------
recvd_UDP_IP = "127.0.0.1"
recvd_UDP_PORT = 7012
calc = True # indicates data received from calc broadcasting (otherwise receive from csv sending script)
# max_data_signif = 4

# Sending server to max  
send_UDP_IP = "127.0.0.1"
send_UDP_PORT = 8000
data_offset = 15 # calc stream offset (not sure why there are 15 extra values at beginning)
max_data_signif = 4

parser = argparse.ArgumentParser()
parser.add_argument("--ip", default=send_UDP_IP,
    help="The ip of the OSC server")
parser.add_argument("--port", type=int, default=send_UDP_PORT,
    help="The port the OSC server is listening on")
args = parser.parse_args()
client = udp_client.SimpleUDPClient(args.ip, args.port)

# set up socket
recvd_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
recvd_sock.bind((recvd_UDP_IP, recvd_UDP_PORT))


import socket
UDP_IP = "192.168.2.64"  # Replace with your device's IP address
UDP_PORT = 5555
MESSAGE = b"Hello  Python!"
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

UDP_IP2 = "192.168.2.63"  # Replace with your device's IP address
UDP_PORT2 = 5555
MESSAGE = b"Hello  Python!"
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)


# ---------------------------------------------------------------------------
# CONFIGURATION - capteur, fenetre et filtre
# ---------------------------------------------------------------------------
# config_sensor=['RightForeArm']
config_sensor=['LeftArm']

# ****!!!calc needs to be true for indices???
#IDX = get_segmentdata_idx_multi(sensor_select=config_sensor, calc=False)
IDX = get_segmentdata_idx_cjg(segment_select=config_sensor,
                    data_select=['sensor_quat','sensor_gyro','sensor_accel'])
print(IDX)

number_of_feature=len(IDX)

NFEATURES = len(config_sensor)*6 # gyro x 3 and accel x 3 (NOT length of quat/gyro/accel)
# NFEATURES = int(6*len(IDX)/10) # use only gyro and accel (drop quat)s


data_list=np.zeros(number_of_feature)

f=1
window_size = 30
filter_order = 4
filter_type = 'bandpass'
filter_cutoff = [4.5,5.5]
freq_idx = np.arange(4,7) # look at power between these frequencies
filter_b, filter_a = signal.butter(filter_order, list(np.array(filter_cutoff)/(60/2)), btype=filter_type)
 
moving_avg = RealTimeMovingAverage(window_size=window_size)



# ---------------------------------------------------------------------------
# Launch - creation de la fenetre Tkinter
# ---------------------------------------------------------------------------

root = tk.Tk()
app = App(root)

root.mainloop()

