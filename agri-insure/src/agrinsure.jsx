import React, { useState, useEffect } from 'react';
import { MapPin, TrendingUp, Shield, DollarSign, Satellite, CloudRain, AlertCircle, CheckCircle, XCircle, Loader, Download, BarChart3, Droplets, Wind, Thermometer } from 'lucide-react';
import MapSelector from './mapselector';"./mapselector"

const AgriInsure = () => {
  const [step, setStep] = useState('service');
  const [service, setService] = useState('');
  const [farmLocation, setFarmLocation] = useState(null);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [downloadingPdf, setDownloadingPdf] = useState(false);

  const [farmerDetails, setFarmerDetails] = useState({
    name: '',
    farm_size: '',
    crop_type: '',
    season: '',
    irrigation_access: '0.5',
    previous_claims: '0',
    farming_experience: '5',
    historical_yield: '',
    base_pay: '5000',
  });

  const [claimDetails, setClaimDetails] = useState({
    claimed_loss: '',
    loss_type: '',
    incident_date: '',
    description: ''
  });

  const API_BASE_URL = 'http://localhost:8000';

  const fetchFromBackend = async (endpoint, data = null, method = 'POST') => {
    try {
      const options = {
        method,
        headers: {
          'Content-Type': 'application/json',
        },
      };

      if (data && method === 'POST') {
        options.body = JSON.stringify(data);
      }

      const response = await fetch(`${API_BASE_URL}${endpoint}`, options);
      
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({ detail: 'Unknown error' }));
        throw new Error(errorData.detail || `HTTP ${response.status}`);
      }

      return await response.json();
    } catch (err) {
      console.error(`API Error (${endpoint}):`, err);
      throw err;
    }
  };

  const processAnalysis = async () => {
    if (!farmLocation) {
      setError("Please set farm location");
      return;
    }
    
    if (!farmerDetails.name || !farmerDetails.farm_size || !farmerDetails.crop_type || !farmerDetails.season) {
      setError("Please fill in all required farmer details");
      return;
    }

    if (service === 'claim' && !claimDetails.claimed_loss) {
      setError("Please enter claimed loss percentage for claim verification");
      return;
    }
    
    setLoading(true);
    setResult(null);
    setError(null);

    try {
      const analysisRequest = {
        service_type: service,
        location: {
          latitude: farmLocation.lat,
          longitude: farmLocation.lng
        },
        farmer_details: {
          name: farmerDetails.name,
          farm_size: parseFloat(farmerDetails.farm_size) || 10.0,
          crop_type: farmerDetails.crop_type,
          season: farmerDetails.season,
          irrigation_access: parseFloat(farmerDetails.irrigation_access) || 0.5,
          previous_claims: parseInt(farmerDetails.previous_claims) || 0,
          farming_experience: parseInt(farmerDetails.farming_experience) || 5,
          historical_yield: parseFloat(farmerDetails.historical_yield) || null,
          base_pay: parseFloat(farmerDetails.base_pay) || 5000
        },
        claimed_loss: service === 'claim' ? parseFloat(claimDetails.claimed_loss) : null
      };

      console.log('Sending analysis request:', analysisRequest);

      const response = await fetchFromBackend('/api/analyze', analysisRequest);

      console.log('Analysis response:', response);

      if (response.success) {
        const analysisResult = response.result;
        
        const transformedResult = {
          type: service,
          satelliteData: analysisResult.satellite_data,
          weatherData: analysisResult.weather_data,
          soilData: analysisResult.soil_data,
          regionalRisk: analysisResult.regional_risk,
          farmScore: analysisResult.farm_score,
          
          ndviData: {
            ndvi: analysisResult.satellite_data.latest_ndvi || 0.5,
            evi: analysisResult.satellite_data.latest_ndvi * 0.85 || 0.425,
            ndwi: analysisResult.satellite_data.latest_ndvi * 0.6 || 0.3,
            trend: analysisResult.satellite_data.trend || 'stable',
            historicalData: (() => {
              const timeSeries = analysisResult.satellite_data.ndvi_time_series;
              console.log('Raw ndvi_time_series from backend:', timeSeries);
              
              if (!timeSeries || !Array.isArray(timeSeries) || timeSeries.length === 0) {
                console.warn('No NDVI time series data available');
                return [];
              }
              
              return timeSeries.map((item, idx) => ({
                month: idx + 1,
                value: typeof item === 'object' ? (item.mean_ndvi || item.ndvi || item.value || 0.5) : (typeof item === 'number' ? item : 0.5)
              })).slice(-12);
            })()
          },

          weatherDataFormatted: {
            temperature: analysisResult.weather_data.temperature || 25,
            rainfall: analysisResult.weather_data.rainfall_7d || 100,
            humidity: analysisResult.weather_data.humidity || 60,
            soilMoisture: analysisResult.weather_data.soil_moisture || 50,
            windSpeed: analysisResult.weather_data.wind_speed || 5,
            riskFactors: analysisResult.weather_data.risk_factors || {
              drought: 0.2,
              flood: 0.1,
              pest: 0.15
            }
          },

          soilDataFormatted: {
            ph: analysisResult.soil_data.ph || 6.5,
            organicCarbon: analysisResult.soil_data.organic_carbon || 18,
            clayContent: analysisResult.soil_data.clay_content || 25,
            sandContent: analysisResult.soil_data.sand_content || 40,
            soilQuality: analysisResult.soil_data.soil_quality_score || 65,
            climateZone: analysisResult.soil_data.climate_zone || 'temperate'
          }
        };

        if (service === 'lending') {
          transformedResult.approved = analysisResult.approved;
          transformedResult.probability = analysisResult.approval_probability;
          transformedResult.creditScore = analysisResult.credit_score.toFixed(2);
          transformedResult.recommendation = analysisResult.recommendation;
        } else if (service === 'claim') {
          transformedResult.valid = analysisResult.recommendation === 'valid';
          transformedResult.probability = 1 - analysisResult.fraud_probability;
          transformedResult.fraudScore = (analysisResult.fraud_probability * 100).toFixed(2);
          transformedResult.claimedLoss = analysisResult.claimed_loss.toFixed(2);
          transformedResult.expectedLoss = analysisResult.expected_loss.toFixed(2);
          transformedResult.discrepancy = analysisResult.discrepancy.toFixed(2);
          transformedResult.weatherSupport = analysisResult.weather_support;
          transformedResult.recommendation = analysisResult.recommendation === 'valid' 
            ? 'Claim verification successful. Satellite and weather data support the claim.'
            : 'Claim shows anomalies. Manual inspection recommended.';
        } else if (service === 'premium') {
          transformedResult.basePremium = analysisResult.base_premium.toFixed(2);
          transformedResult.riskAdjustment = analysisResult.risk_adjustment.toFixed(2);
          transformedResult.calculatedPremium = analysisResult.calculated_premium.toFixed(2);
          transformedResult.discount = analysisResult.discount;
          transformedResult.finalPremium = analysisResult.final_premium.toFixed(2);
          transformedResult.recommendation = analysisResult.recommendation;
        }
      console.log('Transformed Result Check:', {
        type: service,
        hasNdviData: !!transformedResult.ndviData,
        hasHistoricalData: !!transformedResult.ndviData?.historicalData,
        historicalDataLength: transformedResult.ndviData?.historicalData?.length,
        historicalDataSample: transformedResult.ndviData?.historicalData?.slice(0, 3),
        rawNdviTimeSeries: analysisResult.satellite_data?.ndvi_time_series?.slice(0, 3)
      });
      setResult(transformedResult);
      } else {
        throw new Error('Analysis failed: ' + (response.message || 'Unknown error'));
      }

    } catch (err) {
      console.error('Analysis error:', err);
      setError(err.message || 'Failed to analyze farm data. Please check backend connection.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const checkBackend = async () => {
      try {
        await fetchFromBackend('/health', null, 'GET');
        console.log('Backend connected successfully');
      } catch (err) {
        console.warn('Backend connection failed:', err.message);
      }
    };
    checkBackend();
  }, []);

  const ServiceCard = ({ icon: Icon, title, description, value }) => (
    <div
      onClick={() => {
        setService(value);
        setStep('details');
        setError(null);
      }}
      className="bg-white rounded-xl p-6 cursor-pointer border-2 border-transparent hover:border-green-500 transition-all hover:shadow-xl"
    >
      <div className="flex flex-col items-center text-center">
        <div className="bg-green-100 p-4 rounded-full mb-4">
          <Icon className="w-8 h-8 text-green-600" />
        </div>
        <h3 className="text-xl font-bold text-gray-800 mb-2">{title}</h3>
        <p className="text-gray-600 text-sm">{description}</p>
      </div>
    </div>
  );
  
  const downloadPdfReport = async () => {
    if (!result) return;
    setDownloadingPdf(true);
    
    try {
      const reportData = {
        service_type: service,
        location: { lat: farmLocation.lat, lng: farmLocation.lng },
        farmer_details: farmerDetails,
        result: {
          ...result,
          satellite_data: result.satelliteData,
          weather_data: result.weatherData,
          soil_data: result.soilData,
          regional_risk: result.regionalRisk,
          farm_score: result.farmScore
        }
      };

      const response = await fetchFromBackend('/api/generate_report', reportData);
      
      if (response.success && response.report_id) {
        const downloadUrl = `${API_BASE_URL}${response.download_url}`;
        const link = document.createElement('a');
        link.href = downloadUrl;
        link.download = `${response.report_id}.pdf`;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
      }
    } catch (err) {
      setError('Failed to generate PDF: ' + err.message);
    } finally {
      setDownloadingPdf(false);
    }
  };

  const ResultCard = ({ result }) => {
    if (!result) return null;

    return (
      <div className="bg-white rounded-xl p-8 max-w-6xl mx-auto">
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-2xl font-bold text-gray-800">
            {result.type === 'lending' && 'Loan Application Analysis'}
            {result.type === 'claim' && 'Claim Verification Report'}
            {result.type === 'premium' && 'Premium Calculation Report'}
          </h2>
          <button 
            onClick={downloadPdfReport}
            disabled={downloadingPdf}
            className="flex items-center gap-2 bg-green-600 text-white px-4 py-2 rounded-lg hover:bg-green-700 disabled:bg-gray-400 disabled:cursor-not-allowed transition-colors"
          >
            {downloadingPdf ? (
              <>
                <Loader className="w-4 h-4 animate-spin" />
                Generating...
              </>
            ) : (
              <>
                <Download className="w-4 h-4" />
                Download PDF
              </>
            )}
          </button>
        </div>

        <div className={`rounded-xl p-6 mb-6 ${
          result.type === 'lending' ? (result.approved ? 'bg-green-50 border-2 border-green-500' : 'bg-red-50 border-2 border-red-500') :
          result.type === 'claim' ? (result.valid ? 'bg-green-50 border-2 border-green-500' : 'bg-yellow-50 border-2 border-yellow-500') :
          'bg-blue-50 border-2 border-blue-500'
        }`}>
          <div className="flex items-center gap-4 mb-4">
            {result.type === 'lending' && (
              result.approved ? 
                <CheckCircle className="w-12 h-12 text-green-600" /> : 
                <XCircle className="w-12 h-12 text-red-600" />
            )}
            {result.type === 'claim' && (
              result.valid ? 
                <CheckCircle className="w-12 h-12 text-green-600" /> : 
                <AlertCircle className="w-12 h-12 text-yellow-600" />
            )}
            {result.type === 'premium' && <DollarSign className="w-12 h-12 text-blue-600" />}
            <div>
              <h3 className="text-2xl font-bold">
                {result.type === 'lending' && (result.approved ? 'APPROVED' : 'NEEDS REVIEW')}
                {result.type === 'claim' && (result.valid ? 'CLAIM VALID' : 'REQUIRES INSPECTION')}
                {result.type === 'premium' && `₹${result.finalPremium}`}
              </h3>
              <p className="text-gray-600">{result.recommendation}</p>
            </div>
          </div>

          {result.type === 'lending' && (
            <div className="grid grid-cols-3 gap-4 mt-4">
              <div>
                <p className="text-sm text-gray-600">Approval Probability</p>
                <p className="text-2xl font-bold">{(result.probability * 100).toFixed(1)}%</p>
              </div>
              <div>
                <p className="text-sm text-gray-600">Credit Score</p>
                <p className="text-2xl font-bold">{result.creditScore}</p>
              </div>
              <div>
                <p className="text-sm text-gray-600">Farm Health Score</p>
                <p className="text-2xl font-bold">{result.farmScore.toFixed(2)}</p>
              </div>
            </div>
          )}

          {result.type === 'claim' && (
            <div className="grid grid-cols-4 gap-4 mt-4">
              <div>
                <p className="text-sm text-gray-600">Validity Confidence</p>
                <p className="text-2xl font-bold">{(result.probability * 100).toFixed(1)}%</p>
              </div>
              <div>
                <p className="text-sm text-gray-600">Claimed Loss</p>
                <p className="text-2xl font-bold">{result.claimedLoss}%</p>
              </div>
              <div>
                <p className="text-sm text-gray-600">Verified Loss</p>
                <p className="text-2xl font-bold">{result.expectedLoss}%</p>
              </div>
              <div>
                <p className="text-sm text-gray-600">Discrepancy</p>
                <p className="text-2xl font-bold text-orange-600">{result.discrepancy}%</p>
              </div>
            </div>
          )}

          {result.type === 'premium' && (
            <div className="grid grid-cols-4 gap-4 mt-4">
              <div>
                <p className="text-sm text-gray-600">Base Premium</p>
                <p className="text-xl font-bold">₹{result.basePremium}</p>
              </div>
              <div>
                <p className="text-sm text-gray-600">Risk Adjustment</p>
                <p className="text-xl font-bold">+{result.riskAdjustment}%</p>
              </div>
              <div>
                <p className="text-sm text-gray-600">Discount</p>
                <p className="text-xl font-bold text-green-600">-{result.discount}%</p>
              </div>
              <div>
                <p className="text-sm text-gray-600">Farm Score</p>
                <p className="text-xl font-bold">{result.farmScore.toFixed(2)}</p>
              </div>
            </div>
          )}
        </div>

        <div className="grid md:grid-cols-3 gap-6 mb-6">
          <div className="bg-gray-50 rounded-lg p-6">
            <h4 className="font-bold text-gray-800 mb-4 flex items-center gap-2">
              <Satellite className="w-5 h-5 text-blue-600" />
              Satellite Analysis
            </h4>
            <div className="space-y-3">
              <div className="flex justify-between">
                <span className="text-gray-600">NDVI</span>
                <span className="font-bold">{result.ndviData.ndvi.toFixed(3)}</span>
              </div>
              <div className="w-full bg-gray-200 rounded-full h-2">
                <div 
                  className="bg-green-600 h-2 rounded-full"
                  style={{width: `${result.ndviData.ndvi * 100}%`}}
                />
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">EVI</span>
                <span className="font-bold">{result.ndviData.evi.toFixed(3)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">NDWI</span>
                <span className="font-bold">{result.ndviData.ndwi.toFixed(3)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">Trend</span>
                <span className={`font-bold ${result.ndviData.trend === 'improving' ? 'text-green-600' : result.ndviData.trend === 'declining' ? 'text-orange-600' : 'text-gray-600'}`}>
                  {result.ndviData.trend === 'improving' ? '↑' : result.ndviData.trend === 'declining' ? '↓' : '→'}
                </span>
              </div>
            </div>
          </div>

          <div className="bg-gray-50 rounded-lg p-6">
            <h4 className="font-bold text-gray-800 mb-4 flex items-center gap-2">
              <CloudRain className="w-5 h-5 text-blue-600" />
              Weather
            </h4>
            <div className="space-y-3">
              <div className="flex justify-between">
                <span className="text-gray-600">Temp</span>
                <span className="font-bold">{result.weatherDataFormatted.temperature.toFixed(1)}°C</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">Rainfall</span>
                <span className="font-bold">{result.weatherDataFormatted.rainfall.toFixed(0)} mm</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">Humidity</span>
                <span className="font-bold">{result.weatherDataFormatted.humidity.toFixed(0)}%</span>
              </div>
              <div className="pt-2 border-t text-xs space-y-1">
                <div className="flex justify-between">
                  <span>Drought</span>
                  <span className="font-semibold">{(result.weatherDataFormatted.riskFactors.drought * 100).toFixed(0)}%</span>
                </div>
                <div className="flex justify-between">
                  <span>Flood</span>
                  <span className="font-semibold">{(result.weatherDataFormatted.riskFactors.flood * 100).toFixed(0)}%</span>
                </div>
                <div className="flex justify-between">
                  <span>Pest</span>
                  <span className="font-semibold">{(result.weatherDataFormatted.riskFactors.pest * 100).toFixed(0)}%</span>
                </div>
              </div>
            </div>
          </div>

          <div className="bg-gray-50 rounded-lg p-6">
            <h4 className="font-bold text-gray-800 mb-4 flex items-center gap-2">
              <MapPin className="w-5 h-5 text-amber-600" />
              Soil
            </h4>
            <div className="space-y-3">
              <div className="flex justify-between">
                <span className="text-gray-600">Quality</span>
                <span className="font-bold">{result.soilDataFormatted.soilQuality.toFixed(0)}/100</span>
              </div>
              <div className="w-full bg-gray-200 rounded-full h-2">
                <div 
                  className="bg-amber-600 h-2 rounded-full"
                  style={{width: `${result.soilDataFormatted.soilQuality}%`}}
                />
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">pH</span>
                <span className="font-bold">{result.soilDataFormatted.ph.toFixed(1)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">Organic C</span>
                <span className="font-bold">{result.soilDataFormatted.organicCarbon.toFixed(1)} g/kg</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">Zone</span>
                <span className="font-bold capitalize">{result.soilDataFormatted.climateZone}</span>
              </div>
            </div>
          </div>
        </div>
        {(() => {
          console.log('NDVI Data Check:', {
            hasNdviData: !!result.ndviData,
            hasHistoricalData: !!result.ndviData?.historicalData,
            historicalDataLength: result.ndviData?.historicalData?.length,
            historicalData: result.ndviData?.historicalData
          });
          
          const historicalData = result.ndviData?.historicalData;
          
          if (!historicalData || historicalData.length === 0) {
            return (
              <div className="bg-yellow-50 rounded-lg p-6 mb-6 border-2 border-yellow-200">
                <h4 className="font-bold text-gray-800 mb-2 flex items-center gap-2">
                  <BarChart3 className="w-5 h-5 text-yellow-600" />
                  NDVI Historical Trend
                </h4>
                <p className="text-sm text-yellow-700">
                  No historical NDVI data available for this location.
                </p>
              </div>
            );
          }
          
          return (
            <div className="bg-gray-50 rounded-lg p-6 mb-6">
              <h4 className="font-bold text-gray-800 mb-4 flex items-center gap-2">
                <BarChart3 className="w-5 h-5 text-green-600" />
                NDVI Historical Trend (Last {historicalData.length} Periods)
              </h4>
              
              <div className="flex items-end justify-between h-48 gap-1 bg-white p-4 rounded-lg border border-gray-200">
                 {historicalData.map((data, i) => {
                  const heightPercent = Math.max((data.value / 1.0) * 100, 10);
                  const color = data.value > 0.6 ? 'bg-green-500' : 
                              data.value > 0.3 ? 'bg-yellow-500' : 'bg-red-500';
                  
                  return (
                    <div key={i} className="flex-1 flex flex-col justify-end items-center group relative" style={{height: '100%'}}>
                      <div 
                        className={`w-full ${color} rounded-t hover:opacity-80 cursor-pointer transition-all`}
                        style={{height: `${heightPercent}%`}}
                      />
                      <span className="text-xs text-gray-500 mt-2 font-medium">
                        P{i+1}
                      </span>
                      
                      <div className="absolute bottom-full mb-2 hidden group-hover:flex flex-col items-center z-10">
                        <div className="bg-gray-900 text-white text-xs rounded-lg py-2 px-3 whitespace-nowrap shadow-lg">
                          <div className="font-bold">Period {i + 1}</div>
                          <div>NDVI: {data.value.toFixed(3)}</div>
                          <div className="text-gray-300">
                            {data.value > 0.6 ? '🟢 Healthy' : 
                            data.value > 0.3 ? '🟡 Moderate' : '🔴 Poor'}
                          </div>
                        </div>
                        <div className="w-2 h-2 bg-gray-900 transform rotate-45 -mt-1"></div>
                      </div>
                    </div>
                  );
                })}
              </div>
              
              <div className="mt-4 flex justify-between items-center text-xs text-gray-600">
                <div className="flex items-center gap-4">
                  <div className="flex items-center gap-1">
                    <div className="w-3 h-3 bg-green-500 rounded"></div>
                    <span>Healthy (&gt;0.6)</span>
                  </div>
                  <div className="flex items-center gap-1">
                    <div className="w-3 h-3 bg-yellow-500 rounded"></div>
                    <span>Moderate (0.3-0.6)</span>
                  </div>
                  <div className="flex items-center gap-1">
                    <div className="w-3 h-3 bg-red-500 rounded"></div>
                    <span>Poor (&lt;0.3)</span>
                  </div>
                </div>
                <div className="text-gray-500">
                  Hover over bars for details
                </div>
              </div>
              
              <div className="mt-4 grid grid-cols-3 gap-4 pt-4 border-t border-gray-200">
                <div className="text-center">
                  <div className="text-sm text-gray-600">Average</div>
                  <div className="text-lg font-bold text-gray-800">
                    {(historicalData.reduce((sum, d) => sum + d.value, 0) / historicalData.length).toFixed(3)}
                  </div>
                </div>
                <div className="text-center">
                  <div className="text-sm text-gray-600">Highest</div>
                  <div className="text-lg font-bold text-green-600">
                    {Math.max(...historicalData.map(d => d.value)).toFixed(3)}
                  </div>
                </div>
                <div className="text-center">
                  <div className="text-sm text-gray-600">Lowest</div>
                  <div className="text-lg font-bold text-orange-600">
                    {Math.min(...historicalData.map(d => d.value)).toFixed(3)}
                  </div>
                </div>
              </div>
            </div>
          );
        })()}

        <div className="mt-6 flex gap-4">
          <button
            onClick={() => {
              setStep('details');
              setResult(null);
            }}
            className="flex-1 bg-gray-200 text-gray-800 py-3 rounded-lg font-semibold hover:bg-gray-300"
          >
            New Analysis
          </button>
          <button
            onClick={() => {
              setStep('service');
              setService('');
              setFarmLocation(null);
              setResult(null);
            }}
            className="flex-1 bg-green-600 text-white py-3 rounded-lg font-semibold hover:bg-green-700"
          >
            Back to Home
          </button>
        </div>
      </div>
    );
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-green-50 via-blue-50 to-green-50">
      <div className="bg-white shadow-md">
        <div className="max-w-7xl mx-auto px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="bg-green-600 p-2 rounded-lg">
              <Satellite className="w-6 h-6 text-white" />
            </div>
            <div>
              <h1 className="text-2xl font-bold text-gray-800">AGRINSURE</h1>
              <p className="text-xs text-gray-600">AI-Powered Agricultural Intelligence</p>
            </div>
          </div>
          <div className="text-right">
            <p className="text-sm text-gray-600">Satellite • Weather • ML</p>
            <p className="text-xs text-gray-500">Team Hustle Hub</p>
          </div>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-6 py-8">
        {error && (
          <div className="mb-6 bg-red-50 border-2 border-red-500 rounded-xl p-4 flex items-start gap-3">
            <AlertCircle className="w-6 h-6 text-red-600 flex-shrink-0 mt-0.5" />
            <div>
              <h3 className="font-bold text-red-800">Error</h3>
              <p className="text-red-700 text-sm">{error}</p>
            </div>
          </div>
        )}

        {step === 'service' && (
          <div className="text-center mb-8">
            <h2 className="text-4xl font-bold text-gray-800 mb-4">
              Choose Your Service
            </h2>
            <p className="text-gray-600 mb-12">
              AI-powered agricultural financial services
            </p>
            <div className="grid md:grid-cols-3 gap-6 max-w-5xl mx-auto">
              <ServiceCard
                icon={TrendingUp}
                title="Lending Approval"
                description="AI credit assessment using satellite imagery and farm health data"
                value="lending"
              />
              <ServiceCard
                icon={Shield}
                title="Claim Verification"
                description="Automated fraud detection with satellite validation"
                value="claim"
              />
              <ServiceCard
                icon={DollarSign}
                title="Premium Pricing"
                description="Dynamic risk-based insurance premium calculation"
                value="premium"
              />
            </div>
          </div>
        )}

        {step === 'details' && !result && (
          <div className="max-w-5xl mx-auto">
            <button
              onClick={() => {
                setStep('service');
                setError(null);
              }}
              className="mb-6 text-green-600 hover:text-green-700 flex items-center gap-2"
            >
              ← Back to Services
            </button>
            
            <div className="bg-white rounded-xl p-8 mb-6">
              <h2 className="text-2xl font-bold text-gray-800 mb-6">
                {service === 'lending' && 'Loan Application Details'}
                {service === 'claim' && 'Claim Verification Details'}
                {service === 'premium' && 'Premium Calculation Details'}
              </h2>
              
              <div className="grid md:grid-cols-2 gap-6 mb-6">
                <div>
                  <label className="block text-sm font-semibold text-gray-700 mb-2">
                    Farmer Name <span className="text-red-500">*</span>
                  </label>
                  <input
                    type="text"
                    value={farmerDetails.name}
                    onChange={(e) => setFarmerDetails({...farmerDetails, name: e.target.value})}
                    className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-green-500"
                    placeholder="Enter farmer name"
                  />
                </div>
                
                <div>
                  <label className="block text-sm font-semibold text-gray-700 mb-2">
                    Farm Size (hectares) <span className="text-red-500">*</span>
                  </label>
                  <input
                    type="number"
                    step="0.1"
                    value={farmerDetails.farm_size}
                    onChange={(e) => setFarmerDetails({...farmerDetails, farm_size: e.target.value})}
                    className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-green-500"
                    placeholder="e.g., 10.5"
                  />
                </div>
                
                <div>
                  <label className="block text-sm font-semibold text-gray-700 mb-2">
                    Crop Type <span className="text-red-500">*</span>
                  </label>
                  <select
                    value={farmerDetails.crop_type}
                    onChange={(e) => setFarmerDetails({...farmerDetails, crop_type: e.target.value})}
                    className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-green-500"
                  >
                    <option value="">Select crop type</option>
                    <option value="wheat">Wheat</option>
                    <option value="rice">Rice</option>
                    <option value="cotton">Cotton</option>
                    <option value="sugarcane">Sugarcane</option>
                    <option value="maize">Maize</option>
                    <option value="soybean">Soybean</option>
                  </select>
                </div>
                
                <div>
                  <label className="block text-sm font-semibold text-gray-700 mb-2">
                    Season <span className="text-red-500">*</span>
                  </label>
                  <select
                    value={farmerDetails.season}
                    onChange={(e) => setFarmerDetails({...farmerDetails, season: e.target.value})}
                    className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-green-500"
                  >
                    <option value="">Select season</option>
                    <option value="kharif">Kharif (Monsoon)</option>
                    <option value="rabi">Rabi (Winter)</option>
                    <option value="zaid">Zaid (Summer)</option>
                  </select>
                </div>

                {service === 'claim' && (
                  <div>
                    <label className="block text-sm font-semibold text-gray-700 mb-2">
                      Claimed Loss Percentage <span className="text-red-500">*</span>
                    </label>
                    <input
                      type="number"
                      step="0.1"
                      min="0"
                      max="100"
                      value={claimDetails.claimed_loss}
                      onChange={(e) => setClaimDetails({...claimDetails, claimed_loss: e.target.value})}
                      className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-green-500"
                      placeholder="e.g., 45.5"
                    />
                  </div>
                )}

                {(service === 'premium' ) && (
                  <div>
                    <label className="block text-sm font-semibold text-gray-700 mb-2">
                      Base Pay (₹)
                    </label>
                    <input
                      type="number"
                      step="100"
                      value={farmerDetails.base_pay}
                      onChange={(e) => setFarmerDetails({...farmerDetails, base_pay: e.target.value})}
                      className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-green-500"
                      placeholder="Default: 5000"
                    />
                  </div>
                )}

                {service === 'lending' && (
                  <>
                    <div>
                      <label className="block text-sm font-semibold text-gray-700 mb-2">
                        Irrigation Access (0-1)
                      </label>
                      <input
                        type="number"
                        step="0.1"
                        min="0"
                        max="1"
                        value={farmerDetails.irrigation_access}
                        onChange={(e) => setFarmerDetails({...farmerDetails, irrigation_access: e.target.value})}
                        className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-green-500"
                        placeholder="0.0 (none) to 1.0 (full)"
                      />
                    </div>
                    
                    <div>
                      <label className="block text-sm font-semibold text-gray-700 mb-2">
                        Farming Experience (years)
                      </label>
                      <input
                        type="number"
                        value={farmerDetails.farming_experience}
                        onChange={(e) => setFarmerDetails({...farmerDetails, farming_experience: e.target.value})}
                        className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-green-500"
                        placeholder="e.g., 5"
                      />
                    </div>
                  </>
                )}

                {service === 'claim' && (
                  <div>
                    <label className="block text-sm font-semibold text-gray-700 mb-2">
                      Previous Claims
                    </label>
                    <input
                      type="number"
                      min="0"
                      value={farmerDetails.previous_claims}
                      onChange={(e) => setFarmerDetails({...farmerDetails, previous_claims: e.target.value})}
                      className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-green-500"
                      placeholder="e.g., 0"
                    />
                  </div>
                )}

                {service === 'premium' && (
                  <>
                    <div>
                      <label className="block text-sm font-semibold text-gray-700 mb-2">
                        Irrigation Access (0-1)
                      </label>
                      <input
                        type="number"
                        step="0.1"
                        min="0"
                        max="1"
                        value={farmerDetails.irrigation_access}
                        onChange={(e) => setFarmerDetails({...farmerDetails, irrigation_access: e.target.value})}
                        className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-green-500"
                        placeholder="0.0 (none) to 1.0 (full)"
                      />
                    </div>
                    
                    <div>
                      <label className="block text-sm font-semibold text-gray-700 mb-2">
                        Previous Claims
                      </label>
                      <input
                        type="number"
                        min="0"
                        value={farmerDetails.previous_claims}
                        onChange={(e) => setFarmerDetails({...farmerDetails, previous_claims: e.target.value})}
                        className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-green-500"
                        placeholder="e.g., 0"
                      />
                    </div>
                    
                    <div>
                      <label className="block text-sm font-semibold text-gray-700 mb-2">
                        Farming Experience (years)
                      </label>
                      <input
                        type="number"
                        value={farmerDetails.farming_experience}
                        onChange={(e) => setFarmerDetails({...farmerDetails, farming_experience: e.target.value})}
                        className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-green-500"
                        placeholder="e.g., 5"
                      />
                    </div>
                    
                    <div>
                      <label className="block text-sm font-semibold text-gray-700 mb-2">
                        Historical Yield (tons/ha)
                      </label>
                      <input
                        type="number"
                        step="0.1"
                        value={farmerDetails.historical_yield}
                        onChange={(e) => setFarmerDetails({...farmerDetails, historical_yield: e.target.value})}
                        className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-green-500"
                        placeholder="Optional"
                      />
                    </div>
                  </>
                )}
              </div>
            </div>

            <MapSelector 
              farmLocation={farmLocation}
              setFarmLocation={setFarmLocation}
            />

            <button
              onClick={processAnalysis}
              disabled={!farmLocation || loading}
              className="w-full bg-green-600 text-white py-4 rounded-xl font-bold text-lg hover:bg-green-700 disabled:bg-gray-400 disabled:cursor-not-allowed flex items-center justify-center gap-3"
            >
              {loading ? (
                <>
                  <Loader className="w-5 h-5 animate-spin" />
                  Analyzing with Real APIs...
                </>
              ) : (
                <>
                  <Satellite className="w-5 h-5" />
                  Generate Analysis Report
                </>
              )}
            </button>

            {loading && (
              <div className="mt-6 bg-blue-50 rounded-xl p-4">
                <div className="space-y-2">
                  <div className="flex items-center gap-2">
                    <div className="w-2 h-2 bg-blue-600 rounded-full animate-pulse"></div>
                    <p className="text-sm text-blue-800">Fetching satellite NDVI data...</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <div className="w-2 h-2 bg-blue-600 rounded-full animate-pulse"></div>
                    <p className="text-sm text-blue-800">Retrieving weather & climate data...</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <div className="w-2 h-2 bg-blue-600 rounded-full animate-pulse"></div>
                    <p className="text-sm text-blue-800">Computing soil properties...</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <div className="w-2 h-2 bg-blue-600 rounded-full animate-pulse"></div>
                    <p className="text-sm text-blue-800">Running ML models...</p>
                  </div>
                </div>
                <p className="text-xs text-blue-600 mt-4 text-center">
                  This may take 20-40 seconds
                </p>
              </div>
            )}
          </div>
        )}

        {result && <ResultCard result={result} />}
      </div>

      <div className="bg-gray-800 text-white py-6 mt-12">
        <div className="max-w-7xl mx-auto px-6 text-center">
          <p className="text-sm">© 2024 AgriInsure | AI + Satellite + Climate Data</p>
          <p className="text-xs text-gray-400 mt-2">Team Hustle Hub</p>
        </div>
      </div>
    </div>
  );
};

export default AgriInsure;